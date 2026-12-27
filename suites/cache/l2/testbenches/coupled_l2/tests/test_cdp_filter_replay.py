"""Replay accepted L2Top histories and check lane-0 TileLink and CDP outputs."""

from ucv.runtime import historical_path

import hashlib
import json
from pathlib import Path

import pytest

from ..env.monitor import cdp_observations

from ..env.bundle import KEYWORD_INPUTS

from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase


VECTOR_DIR = (
    historical_path("l2", "coupled_l2")
    / "operator_inputs"
    / "release-235-native-20261215"
    / "vectors"
)
VECTOR_NAMES = ("trained-v2", "pmp-denied", "cold-vpn", "malformed-pointer")
CDP_ROOT = "CoupledL2Dut_top.CoupledL2.prefetcher.cdp."
CHI_LINE_FILL_OPCODE = 0x26
L1_BEAT_BITS = 256
COLD_ADDRESS = 0x80000000
READBACK_ADDRESS = 0x80020000
POINTER = 0x8000004080
TL_A_GET = 4
TL_A_ACQUIRE_BLOCK = 6
TL_C_RELEASE = 6
TL_D_ACCESS_ACK_DATA = 1
TL_D_GRANT_DATA = 5
TL_D_RELEASE_ACK = 6
L1_FIELDS = {
    "a": ("opcode", "param", "size", "source", "address", "corrupt",
          "user_alias", "user_needHint", "user_reqSource", "user_vaddr"),
    "c": ("opcode", "param", "size", "source", "address", "corrupt", "data"),
    "e": ("sink",),
}


def _peer_data(changes, name):
    """Decode the two backing-store lines from the archived CHI RX input."""
    # review.md in cdp-filter-query-20261211 identifies the request pair.
    # On this registered CHI DAT interface, DataID occupies [80:79] and Data [385:130].
    readback_tick = 2295 if name == "cold-vpn" else 6613
    lines = {}
    for address, first_tick in ((COLD_ADDRESS, 2149), (READBACK_ADDRESS, readback_tick)):
        beats = []
        for index in range(2):
            flit = changes[(first_tick - 1) // 2 + index]["io_lcreditCHI_rx_dat_flit"]
            assert (flit >> 79) & 3 == 2 * index
            beats.append((flit >> 130) & ((1 << L1_BEAT_BITS) - 1))
        assert beats[0] != beats[1]
        lines[address] = beats
    pointer = POINTER + (name == "malformed-pointer")
    assert lines[READBACK_ADDRESS][0] & ((1 << 64) - 1) == pointer
    return lines


def _check_l1_completion(events, responses, lines, training_count, last_tick):
    """Match each recorded request to exactly its consumed D beats and applicable E."""
    requests = events["a"]
    releases = events["c"]
    grant_acks = events["e"]
    assert len(requests) == training_count + 2
    assert len(releases) == training_count
    assert len(grant_acks) == training_count + 1
    consumed = iter(responses)
    for index, (a_tick, request) in enumerate(requests):
        opcode, _, size, source, address, *_ = request
        next_a_tick = requests[index + 1][0] if index + 1 < len(requests) else last_tick + 1
        assert size == 6
        if index == 0:
            assert (opcode, address) == (TL_A_GET, COLD_ADDRESS)
            d_opcode, deadline, grant_sink = TL_D_ACCESS_ACK_DATA, next_a_tick, None
        else:
            expected_address = COLD_ADDRESS if index <= training_count else READBACK_ADDRESS
            assert (opcode, address) == (TL_A_ACQUIRE_BLOCK, expected_address)
            deadline, (grant_sink,) = grant_acks[index - 1]
            assert a_tick < deadline < next_a_tick
            d_opcode = TL_D_GRANT_DATA
        previous_tick = a_tick
        for expected_data in lines[address]:
            response = next(consumed, None)
            assert response is not None, f"missing D data for A at tick {a_tick}"
            tick, opcode, observed_source, sink, denied, corrupt, data = response
            assert previous_tick < tick < deadline, response
            assert (opcode, observed_source, denied, corrupt, data) == (
                d_opcode, source, 0, 0, expected_data,
            ), (a_tick, response, hex(expected_data))
            if grant_sink is not None:
                assert sink == grant_sink, (a_tick, response, grant_sink)
            previous_tick = tick
        if 1 <= index <= training_count:
            release_tick, release = releases[index - 1]
            assert deadline < release_tick < next_a_tick
            assert release[:6] == (TL_C_RELEASE, 1, 6, source, address, 0)
            response = next(consumed, None)
            assert response is not None, f"missing ReleaseAck for C at tick {release_tick}"
            tick, opcode, observed_source, _, denied, _, _ = response
            assert release_tick < tick < next_a_tick, response
            assert (opcode, observed_source, denied) == (TL_D_RELEASE_ACK, source, 0), response
    assert next(consumed, None) is None, "unexpected additional lane-0 D consumption"


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset", "parent_pre_eval_low"], indirect=True)
@pytest.mark.parametrize("name", VECTOR_NAMES)
def test_cdp_filter_parent_replay(coupled_l2_native_dut, name, record_property):
    """Check consumed TileLink, filter responses, translation and CHI requests."""
    raw = (VECTOR_DIR / f"{name}.json").read_bytes()
    data = json.loads(raw)
    record_property("parent_vector_sha256", hashlib.sha256(raw).hexdigest())
    record_property("parent_source_sha256", data["source"])
    changes = {int(edge): values for edge, values in data["changes"].items()}
    lines = _peer_data(changes, name)
    training_count = 3 if name == "cold-vpn" else 130
    dut = coupled_l2_native_dut
    ports = dut.GetXPort()
    inputs = {
        key: ports.Get(key)
        for key in ports.GetKeys()
        if key != "clock" and ports.Get(key).IsInIO()
    }
    first_edge = changes[0]
    assert first_edge["reset"] == 1
    assert len(first_edge) == 150
    first_edge.update(dict.fromkeys(KEYWORD_INPUTS, 0))
    assert len(inputs) == 154
    assert inputs.keys() == first_edge.keys()

    query_valid = dut.GetInternalSignal(CDP_ROOT + "filterTable.io_queryReq_valid")
    query_ready = dut.GetInternalSignal(CDP_ROOT + "filterTable.io_queryReq_ready")
    query_source = dut.GetInternalSignal(CDP_ROOT + "ftQueryArb.io_chosen")

    query_set = dut.GetInternalSignal(CDP_ROOT + "filterTable.io_queryReq_bits_setIdx")
    reply_valid = dut.GetInternalSignal(CDP_ROOT + "filterTable.io_queryRsp_valid")
    reply_source = dut.GetInternalSignal(CDP_ROOT + "ftQueryChosen")

    lane_fields = {
        channel: tuple(f"auto_in_0_{channel}_bits_{field}" for field in fields)
        for channel, fields in L1_FIELDS.items()
    }
    # E is a valid-only event on this CoupledL2 boundary.
    l1_ready = {channel: ports.Get(f"auto_in_0_{channel}_ready") for channel in ("a", "c")}
    d_pins = tuple(
        ports.Get(f"auto_in_0_d_bits_{field}")
        for field in ("opcode", "source", "sink", "denied", "corrupt", "data")
    )
    levels = {}
    l1_events = {channel: [] for channel in L1_FIELDS}
    d_events = []
    queries = []
    replies = []
    translations = []
    chi_requests = []
    source_zero_accepts = 0
    source_one_accept_ticks = []

    for edge in range(data["edges"]):
        delta = changes.get(edge, {})
        levels.update(delta)
        for key, value in delta.items():
            inputs[key].ImmSet(value)
        dut.RefreshComb()

        if edge >= 12:
            tick = 2 * edge + 1
            for channel, fields in lane_fields.items():
                valid_key = f"auto_in_0_{channel}_valid"
                offered = levels[valid_key]
                valid = inputs[valid_key].value
                assert valid == offered, (tick, channel, "valid")
                if offered:
                    if channel in l1_ready:
                        assert l1_ready[channel].value, (tick, channel)
                    observed = tuple(int(inputs[field].value) for field in fields)
                    assert observed == tuple(levels[field] for field in fields), (tick, channel)
                    l1_events[channel].append((tick, observed))
            if dut.auto_in_0_d_valid.value and dut.auto_in_0_d_ready.value:
                d_events.append((tick, *(int(pin.value) for pin in d_pins)))

            translation, flit = cdp_observations(dut)
            if translation is not None:
                translations.append(translation)
            if flit is not None:
                opcode = (flit >> 62) & 0x7F
                address = (flit >> 72) & ((1 << 48) - 1)
                chi_requests.append((opcode, address))

            if reply_valid.value:
                replies.append((tick, reply_source.value))
            if query_valid.value and query_ready.value:
                source = query_source.value
                assert query_set.value == (COLD_ADDRESS >> 18) & 0x3F, (tick, source)
                queries.append((tick, source))
                if source == 1:
                    source_one_accept_ticks.append(tick)
                else:
                    assert query_source.value == 0
                    source_zero_accepts += 1

        dut.Step(1)

    assert dut.GetXClock().GetHalfTick() == 2 * data["edges"]
    _check_l1_completion(l1_events, d_events, lines, training_count, 2 * data["edges"] - 1)
    assert source_zero_accepts == training_count
    # Source-matched operator captures establish a reply one rising edge after acceptance.
    assert replies == [(tick + 2, source) for tick, source in queries]

    pointer = POINTER
    has_translation_request = name in ("trained-v2", "pmp-denied")
    assert translations == ([(pointer, 1)] if has_translation_request else [])

    expected_addresses = [COLD_ADDRESS, READBACK_ADDRESS]
    if name == "trained-v2":
        # 4 KiB physical-page base plus successive 64 B cache-line offsets.
        expected_addresses.extend(
            COLD_ADDRESS | ((pointer + 64 * index) & 0xFFF)
            for index in range(3)
        )
        assert source_one_accept_ticks == [6649, 6651, 6653]
    else:
        assert source_one_accept_ticks == []

    assert chi_requests == [
        (CHI_LINE_FILL_OPCODE, address) for address in expected_addresses
    ]


# Source-bound inner CoupledL2 replay from the parent cross-page experiment.
CROSS_DIR = VECTOR_DIR.parent.parent / "cdp-cross-slice3-20261215"
CROSS_INPUT_SHA = "999662b0eef66af4329aae000a9d2b4eadc32020ee360f903d7b97529d76f7d9"
CROSS_PEER_SHA = "3ec700b763d349532b88488543c2915e4232cebb04e04a97f179b2a3172550fa"
CROSS_FST_SHA = "aaf9f5227c418db10484db2a859bb5f4f93cc0054514fc9a9d001baa8335fea2"
RETRY_DIR = CROSS_DIR.with_name("cdp-retry-provenance-20261216")
RETRY_INPUT_SHA = "d9bb9a46e97c4df53a11ce4fea155d70ccc8a40de524d91792579ea1cf67bcb6"
RETRY_FST_SHA = "643b13e5c9413df3d2e15a45ede675776df7bdbb2da86a4c404357b07c1c10ea"
CROSS_POINTER = 0x8000004FC0
LINE_BYTES = 64
PAGE_BYTES = 4096
ROOT = "CoupledL2Dut_top.CoupledL2."
CHI = "io_lcreditCHI_"


def _bound_bytes(path, expected_sha):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected_sha, path
    return data


def _bits(word, low, width):
    return (word >> low) & ((1 << width) - 1)


def _cdp_page_plan(pointer):
    """Derive expected translations and payloads from the parent peer policy."""
    lines = [pointer + i * LINE_BYTES for i in range(3)]
    first_line_of_page = {}
    for line in lines:
        first_line_of_page.setdefault(line // PAGE_BYTES, line)
    page_bases = {
        page: 0x80008000 + i * PAGE_BYTES
        for i, page in enumerate(sorted(first_line_of_page))
    }

    def translate(line):
        return page_bases[line // PAGE_BYTES] + line % PAGE_BYTES

    translations = {line: translate(line) for line in first_line_of_page.values()}
    templates = tuple(
        int(line.split()[-1], 16)
        for line in _bound_bytes(CROSS_DIR / "peer-template.log", CROSS_PEER_SHA).decode().splitlines()
        if line.startswith("RN DAT ")
    )
    assert len(templates) == 2
    assert tuple(_bits(word, 79, 2) for word in templates) == (0, 2)
    data = {
        COLD_ADDRESS: tuple(_bits(word, 130, 256) for word in templates),
        READBACK_ADDRESS: (pointer, 0),
        **{translate(line): (0, 0) for line in lines},
    }
    return translations, templates, data


def _cross_peer_dat(template, req, payload):
    """Apply the documented parent peer's target, identity and data rebinds."""
    parity = sum(
        int(byte.bit_count() % 2 == 0) << index
        for index, byte in enumerate(payload.to_bytes(32, "little"))
    )
    for low, width, value in (
        (4, 11, _bits(req, 15, 11)),
        (26, 12, _bits(req, 26, 12)),
        (130, 256, payload),
        (386, 32, parity),
    ):
        template = (template & ~(((1 << width) - 1) << low)) | (value << low)
    return template


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_cdp_cross_page_slice3_bank1(coupled_l2_native_dut, record_property):
    """Match a cross-page CDP prefetch to its actual slice-3 bank-1 refill."""
    _check_cdp_page_replay(
        coupled_l2_native_dut, record_property, CROSS_DIR / "inputs.json", CROSS_INPUT_SHA, CROSS_FST_SHA,
        CROSS_POINTER, miss_first=False,
    )


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize(
    "name,input_sha,fst_sha,pointer",
    [
        pytest.param("cross-miss", RETRY_INPUT_SHA, RETRY_FST_SHA, CROSS_POINTER, id="cross-page"),
        pytest.param(
            "positive-miss",
            "780921bee55e5c1611349f1478dc7a5e0fcc288f073c1d16371d4ab38ea93bc8",
            "ad137cd860ae3e02a0d585dd09127800c0680c6ad6eafd19e40e8b11a0bdd764",
            0x7F8000004080,
            id="single-page",
        ),
    ],
)
def test_cdp_first_miss_retry(coupled_l2_native_dut, record_property, name, input_sha, fst_sha, pointer):
    """Each page's first miss must be followed by a successful retry before its prefetches."""
    _check_cdp_page_replay(
        coupled_l2_native_dut, record_property, RETRY_DIR / f"{name}-inputs.json", input_sha, fst_sha,
        pointer, miss_first=True,
    )


def _check_cdp_page_replay(dut, record_property, path, input_sha, fst_sha, pointer, *, miss_first):
    vector = json.loads(_bound_bytes(path, input_sha))
    assert vector["source"] == fst_sha
    changes = {int(edge): delta for edge, delta in vector["changes"].items()}
    assert vector["edges"] == 3418 and 0 == min(changes) <= max(changes) < vector["edges"]
    assert [(i, delta["reset"]) for i, delta in changes.items() if "reset" in delta] == [
        (0, 1), (9, 0),
    ]
    record_property("parent_vector_sha256", input_sha)
    record_property("parent_source_sha256", fst_sha)
    record_property("peer_template_sha256", CROSS_PEER_SHA)
    translations, templates, data = _cdp_page_plan(pointer)
    target_address = translations[pointer]
    # Four 64-byte-interleaved slices, with the local set selecting the bank.
    target_slice = _bits(target_address, 6, 2)
    target_set = _bits(target_address, 8, 10)
    target_bank = target_set % 2
    assert sum(_bits(address, 6, 2) == target_slice for address in data) == 1

    ports = dut.GetXPort()
    all_ports = {name: ports.Get(name) for name in ports.GetKeys()}
    inputs = {name: pin for name, pin in all_ports.items() if name != "clock" and pin.IsInIO()}
    assert len(changes[0]) == 150
    changes[0].update(dict.fromkeys(KEYWORD_INPUTS, 0))
    assert len(inputs) == 154 and changes[0].keys() == inputs.keys()

    def internal(name):
        pin = dut.GetInternalSignal(ROOT + name)
        assert pin is not None, f"missing native probe: {name}"
        return pin

    def get(name):
        return int(all_ports[name].value)

    def sample(pins):
        return tuple(int(pin.value) for pin in pins)

    slices = range(4)
    rx_dest = [internal(f"slices_{i}.io_out_rx_dat_valid") for i in slices]
    rx_fields = [
        tuple(internal(f"slices_{i}.io_out_rx_dat_bits_{field}") for field in ("txnID", "dataID"))
        for i in slices
    ]
    bank_pins = tuple(
        internal(f"slices_{target_slice}.dataStorage." + name)
        for name in ("bankAccept", "bankAccept_1", "io_req_valid", "io_req_bits_wen", "io_req_bits_set")
    )
    # The independent parent peer selects first-miss per page and uses default memory.
    default_tlb_response = {
        "pbmt": 0,
        "excp_0_gpf_ld": 0,
        "excp_0_pf_ld": 0,
        "excp_0_af_ld": 0,
    }
    expected_attempts = 2 if miss_first else 1
    tlb_requests = {va: [] for va in translations}
    tlb_responses = {va: [] for va in translations}
    successful_translations = {}
    tlb_request_order = []
    awaiting_translation = None
    reqs, rx_beats, routed_beats, ack_ticks, bank_writes = {}, [], {}, [], []
    pending = {}
    ready_to_route = []
    l1 = {channel: [] for channel in L1_FIELDS}
    d = []
    credits = dict.fromkeys(("req", "rsp", "rx_dat"), 0)
    credit_ports = {"req": "tx_req_lcrdv", "rsp": "tx_rsp_lcrdv", "rx_dat": "rx_dat_lcrdv"}
    # The cross-page histories accept a new request on an old response edge.
    # Their public checks remain useful, but they are outside single-inflight coverage.
    single_inflight = len(translations) == 1
    consumed_responses = []
    latched_responses = []
    sent_lines = {}
    if single_inflight:
        consumer_path = "prefetcher.cdp.sendUnit."
        arbiter_path = "prefetcher.tlbReqArb."
        local_pins = {
            field: internal(consumer_path + field)
            for field in (
                "io_tlbReq_req_ready", "io_tlbReq_req_valid",
                "io_tlbReq_req_bits_vaddr", "io_tlbReq_req_bits_isPrefetch",
                "tlb_s2_valid", "tlb_s2_addr",
                "tlb_s3_valid", "tlb_s3_addr", "tlb_s3_rsp_valid",
                "tlb_s3_rsp_bits_miss", "tlb_s3_rsp_bits_paddr_0", "s3_drop",
                "io_out_ready", "io_out_valid", "io_out_bits_tag", "io_out_bits_set",
            )
        }
        local_pins["vbop_valid"] = internal(arbiter_path + "io_in_0_valid")
        expected_lines = data.keys() - {COLD_ADDRESS, READBACK_ADDRESS}

    quiet_ports = (
        tuple(f"auto_in_{lane}_{ch}_valid" for lane in (1, 2, 3) for ch in ("a", "b", "c", "d", "e"))
        + ("auto_in_0_b_valid", "auto_mmioBridge_mmio_in_a_valid", "auto_mmioBridge_mmio_in_d_valid",
           CHI + "tx_dat_flitv", CHI + "rx_snp_flitv", CHI + "rx_rsp_flitv")
    )

    for edge in range(vector["edges"]):
        tick = 2 * edge + 1
        for name, value in changes.get(edge, {}).items():
            inputs[name].ImmSet(value)
        dut.RefreshComb()
        if not get("reset"):
            assert not any(get(name) for name in quiet_ports), (tick, "unrelated traffic")
            for channel, fields in L1_FIELDS.items():
                if get(f"auto_in_0_{channel}_valid"):
                    assert channel == "e" or get(f"auto_in_0_{channel}_ready"), (tick, channel)
                    l1[channel].append((tick, tuple(get(f"auto_in_0_{channel}_bits_{f}") for f in fields)))
            if get("auto_in_0_d_valid"):
                assert get("auto_in_0_d_ready"), (tick, "lane-0 D not consumed")
                d.append((tick, *(get(f"auto_in_0_d_bits_{f}")
                                  for f in ("opcode", "source", "sink", "denied", "corrupt", "data"))))

            tlb = "io_l2_tlb_req_"
            req_valid = get(tlb + "req_valid")
            resp_valid = get(tlb + "resp_valid")
            if single_inflight:
                local = {name: int(pin.value) for name, pin in local_pins.items()}
                assert not local["vbop_valid"] and not (req_valid and resp_valid), (
                    tick, "not a single-source, single-inflight CDP edge",
                )
                assert req_valid == (local["io_tlbReq_req_valid"] & local["io_tlbReq_req_ready"]), (
                    tick, "public request did not match CDP acceptance",
                )
                if local["tlb_s3_valid"] and local["tlb_s3_rsp_valid"]:
                    idx = len(latched_responses)
                    assert idx < len(consumed_responses), (tick, "unsolicited SentUnit response")
                    response_tick, va, miss, pa = consumed_responses[idx]
                    actual = (local["tlb_s3_addr"], local["tlb_s3_rsp_bits_miss"],
                              local["tlb_s3_rsp_bits_paddr_0"], local["s3_drop"])
                    assert response_tick < tick and actual == (va, miss, pa, 0), (tick, actual, va, miss, pa)
                    latched_responses.append((tick, va, miss))
                if local["io_out_valid"] and local["io_out_ready"]:
                    address = ((local["io_out_bits_tag"] << 10) | local["io_out_bits_set"]) * LINE_BYTES
                    assert address in expected_lines and address not in sent_lines, (tick, hex(address))
                    assert latched_responses and latched_responses[-1][0] < tick, (
                        tick, "CDP sent a line before consuming a successful translation",
                    )
                    _, va, miss = latched_responses[-1]
                    assert not miss and address // PAGE_BYTES == translations[va] // PAGE_BYTES, (
                        tick, hex(va), hex(address), "CDP sent a line without same-page success",
                    )
                    sent_lines[address] = tick
            if resp_valid:
                assert awaiting_translation is not None, (tick, "unsolicited TLB response")
                va, request_tick = awaiting_translation
                assert request_tick < tick, (tick, va, request_tick)
                expected_miss = int(miss_first and not tlb_responses[va])
                expected_pa = 0 if expected_miss else translations[va]
                for field, expected in {
                    "paddr_0": expected_pa, "miss": expected_miss, **default_tlb_response,
                }.items():
                    port = tlb + "resp_bits_" + field
                    actual = get(port)
                    assert actual == expected, (
                        f"tick={tick} VA={va:#x} {port}: actual={actual} expected={expected}"
                    )
                if single_inflight:
                    assert (local["tlb_s2_valid"], local["tlb_s2_addr"]) == (1, va), (
                        tick, hex(va), "TLB response did not match SentUnit's waiting request",
                    )
                    consumed_responses.append((tick, va, get(tlb + "resp_bits_miss"), get(tlb + "resp_bits_paddr_0")))
                if not expected_miss:
                    successful_translations[va] = tick
                tlb_responses[va].append((tick, expected_miss))
                awaiting_translation = None
            if req_valid:
                va = get(tlb + "req_bits_vaddr")
                assert get(tlb + "req_bits_isPrefetch") and va in translations, (tick, hex(va))
                if single_inflight:
                    assert (local["io_tlbReq_req_bits_vaddr"], local["io_tlbReq_req_bits_isPrefetch"]) == (va, 1), (
                        tick, hex(va), "local and public CDP requests disagree",
                    )
                    if tlb_requests[va]:
                        assert latched_responses and latched_responses[-1][0] < tick, (tick, "retry before local miss")
                        assert latched_responses[-1][1:] == (va, 1), (tick, "retry did not follow same-page miss")
                assert awaiting_translation is None, (tick, va, awaiting_translation)
                assert va not in successful_translations and len(tlb_requests[va]) < expected_attempts, (
                    tick, hex(va), tlb_requests[va], tlb_responses[va],
                )
                tlb_request_order.append(va)
                tlb_requests[va].append(tick)
                awaiting_translation = (va, tick)
            assert not get("io_l2_tlb_req_pmp_resp_ld") and not get("io_l2_tlb_req_pmp_resp_mmio"), tick

            if get(CHI + "tx_req_flitv"):
                req = get(CHI + "tx_req_flit")
                address = _bits(req, 72, 48)
                txn = _bits(req, 26, 12)
                assert get(CHI + "tx_linkactivereq") and get(CHI + "tx_linkactiveack"), tick
                assert credits["req"] > 0 and txn not in pending, (tick, credits, txn)
                assert (_bits(req, 62, 7), _bits(req, 69, 3)) == (CHI_LINE_FILL_OPCODE, 6), (tick, req)
                assert address in data and address not in reqs, (tick, hex(address), reqs)
                if address in (COLD_ADDRESS, READBACK_ADDRESS):
                    assert l1["a"] and l1["a"][-1][0] < tick and l1["a"][-1][1][4] == address
                else:
                    matched_page = [va for va, pa in translations.items()
                                    if pa // PAGE_BYTES == address // PAGE_BYTES]
                    assert len(matched_page) == 1, (tick, hex(address), matched_page)
                    success_tick = successful_translations.get(matched_page[0])
                    assert success_tick is not None and success_tick < tick, (
                        tick, hex(address), "prefetch before successful translation",
                    )
                reqs[address] = tick
                pending[txn] = (address, req, 0)
                credits["req"] -= 1

            if get(CHI + "rx_dat_flitv"):
                word = get(CHI + "rx_dat_flit")
                txn = _bits(word, 26, 12)
                assert get(CHI + "rx_linkactivereq") and get(CHI + "rx_linkactiveack"), tick
                assert credits["rx_dat"] > 0 and txn in pending, (tick, credits, txn)
                address, req, index = pending[txn]
                assert reqs[address] < tick and _bits(word, 79, 2) == 2 * index
                assert word == _cross_peer_dat(templates[index], req, data[address][index]), (
                    tick, hex(address), index, hex(word),
                )
                rx_beats.append((tick, address, index))
                ready_to_route.append((tick, address, txn, index))
                credits["rx_dat"] -= 1
                if index == 1:
                    del pending[txn]
                else:
                    pending[txn] = (address, req, 1)

            destinations = sample(rx_dest)
            if any(destinations):
                assert ready_to_route, (tick, destinations)
                received_tick, address, txn, index = ready_to_route.pop(0)
                lane = _bits(address, 6, 2)
                assert received_tick < tick and destinations == tuple(i == lane for i in slices), (
                    tick, hex(address), destinations,
                )
                assert sample(rx_fields[lane]) == (txn & 0x1FF, 2 * index), (tick, txn, index)
                routed_beats.setdefault(address, []).append(tick)

            if get(CHI + "tx_rsp_flitv"):
                rsp = get(CHI + "tx_rsp_flit")
                assert get(CHI + "tx_linkactivereq") and get(CHI + "tx_linkactiveack"), tick
                completed = sum(len(ticks) == 2 and ticks[-1] < tick for ticks in routed_beats.values())
                assert credits["rsp"] > 0 and len(ack_ticks) < completed, (tick, credits, completed)
                assert (_bits(rsp, 38, 5), _bits(rsp, 4, 11), _bits(rsp, 26, 12)) == (2, 2, 0)
                ack_ticks.append(tick)
                credits["rsp"] -= 1

            bank0, bank1, valid, wen, set_index = sample(bank_pins)
            if valid or bank0 or bank1:
                target_beats = routed_beats.get(target_address, ())
                assert len(target_beats) == 2 and target_beats[-1] < tick and not bank_writes
                expected = (1 - target_bank, target_bank, 1, 1, target_set)
                assert (bank0, bank1, valid, wen, set_index) == expected, (
                    tick, target_slice, (bank0, bank1, valid, wen, set_index), expected,
                )
                bank_writes.append(tick)
            for kind, port in credit_ports.items():
                credits[kind] += get(CHI + port)
        dut.Step(1)

    assert awaiting_translation is None and successful_translations.keys() == translations.keys()
    assert list(dict.fromkeys(tlb_request_order)) == list(translations), tlb_request_order
    for va in translations:
        assert len(tlb_requests[va]) == len(tlb_responses[va]) == expected_attempts, (
            hex(va), tlb_requests[va], tlb_responses[va],
        )
    assert list(reqs)[:2] == [COLD_ADDRESS, READBACK_ADDRESS] and reqs.keys() == data.keys(), reqs
    assert len(rx_beats) == 2 * len(data) and not pending and not ready_to_route
    assert routed_beats.keys() == data.keys() and all(len(ticks) == 2 for ticks in routed_beats.values())
    assert len(ack_ticks) == len(data) and len(bank_writes) == 1
    last_tick = 2 * vector["edges"] - 1
    assert last_tick - max(ack_ticks[-1], bank_writes[0]) >= 100
    assert dut.GetXClock().GetHalfTick() == last_tick + 1
    _check_l1_completion(l1, d, data, 130, last_tick)
    if single_inflight:
        assert len(latched_responses) == len(consumed_responses) == expected_attempts
        assert sent_lines.keys() == expected_lines, sent_lines
        assert all(tick < reqs[address] for address, tick in sent_lines.items()), (sent_lines, reqs)
        coverage = CoupledL2Coverage()
        for tick, _, miss, _ in consumed_responses:
            # Commit the measured response only after the retry or same-page send
            # and the independent TL/CHI completion checks have all passed.
            coverage.sample(Observation(
                "SC-TLB-PMP", "translation_miss" if miss else "translated",
                tick // 2, SamplePhase.RISE,
                ROOT + consumer_path + "tlb_s2_valid/tlb_s2_addr+io_tlbReq_resp_valid",
            ))
        record_property("cdp_single_inflight_consumption", json.dumps({
            "responses": consumed_responses, "latched": latched_responses, "sends": sent_lines,
        }))
    record_property("cross_page_checked_tlb_fields", json.dumps({"miss": 0, **default_tlb_response}))
    record_property("cross_page_preedge_ticks", json.dumps({
        "tlb_req": {va: ticks[0] for va, ticks in tlb_requests.items()} if not miss_first else tlb_requests,
        "tlb_resp": successful_translations if not miss_first else tlb_responses,
        "chi_req": reqs, "chi_rx_dat": rx_beats, "slice_rx_dat": routed_beats,
        "tx_compack": ack_ticks, f"bank{target_bank}": bank_writes,
    }))
