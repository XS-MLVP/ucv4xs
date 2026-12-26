"""Constrained-random real-DUT scenario tests for active MainPipe scenarios.

Every case derives its inputs deterministically from the ToffeeUT requested
seed (the same value wired into the native DUT constructor by conftest.py via
+verilator+seed) and drives a legal transaction through the environment
transaction API.  Expected values are computed by the independent oracles
already used by the directed tests (ORA-LINE64/ORA-MASK-INV, ORA-ALU,
ORA-COH, ORA-REFILL, ORA-PREF, ORA-ADDR); nothing is read from DUT outputs to
build an expectation.  Directed boundary combinations remain covered by the
API/scenario tests; random sampling here only extends the input/data/way/
probe/mask/address combination space.
"""

import random

import pytest

# Independent candidate semantic tables (same inferred encodings as the
# directed tests; see docs/spec/verification/MainPipe.md section 10).
COH_NOTHING = 0
COH_BRANCH = 1
COH_TRUNK = 2
COH_DIRTY = 3

PROBE_TO_T = 0
PROBE_TO_B = 1
PROBE_TO_N = 2

WB_PARAM_TTO_T = 3
WB_PARAM_TTO_B = 0
WB_PARAM_TTO_N = 1
WB_PARAM_BTO_B = 4
WB_PARAM_BTO_N = 2
WB_PARAM_NTO_N = 5

STORE_SOURCE = 1
PREFETCH_SOURCE = 3
LOAD_SOURCE = 0
AMO_SOURCE = 2

CMD_M_XRD = 0
CMD_M_XWR = 1
CMD_M_PFR = 2
CMD_M_XADD = 8
CMD_M_XCHG = 1

CAS_CMD = {
    "B": 0x1A,
    "H": 0x1B,
    "W": 0x1C,
    "D": 0x1D,
    "Q": 0x18,
}
CAS_BYTES = {"B": 1, "H": 2, "W": 4, "D": 8, "Q": 16}

MASK_ALL_ONES_64 = (1 << 64) - 1

PROBE_TRANSITIONS = {
    (COH_NOTHING, PROBE_TO_T): (COH_NOTHING, WB_PARAM_NTO_N),
    (COH_BRANCH, PROBE_TO_T): (COH_BRANCH, WB_PARAM_BTO_B),
    (COH_TRUNK, PROBE_TO_T): (COH_TRUNK, WB_PARAM_TTO_T),
    (COH_DIRTY, PROBE_TO_T): (COH_TRUNK, WB_PARAM_TTO_T),
    (COH_NOTHING, PROBE_TO_B): (COH_NOTHING, WB_PARAM_NTO_N),
    (COH_BRANCH, PROBE_TO_B): (COH_BRANCH, WB_PARAM_BTO_B),
    (COH_TRUNK, PROBE_TO_B): (COH_BRANCH, WB_PARAM_TTO_B),
    (COH_DIRTY, PROBE_TO_B): (COH_BRANCH, WB_PARAM_TTO_B),
    (COH_NOTHING, PROBE_TO_N): (COH_NOTHING, WB_PARAM_NTO_N),
    (COH_BRANCH, PROBE_TO_N): (COH_NOTHING, WB_PARAM_BTO_N),
    (COH_TRUNK, PROBE_TO_N): (COH_NOTHING, WB_PARAM_TTO_N),
    (COH_DIRTY, PROBE_TO_N): (COH_NOTHING, WB_PARAM_TTO_N),
}


@pytest.fixture
def random_seed(request):
    """Requested ToffeeUT seed (same value the native fixture receives)."""
    value = request.config.getoption("toffee_ut_seed")
    return 1 if value is None else int(value)


def _rng(seed, salt):
    mixed = (seed * 6364136223846793005 + salt * 1442695040888963407) & (
        (1 << 64) - 1
    )
    return random.Random(mixed)


def _width(env, raw):
    return env.bundle.spec(raw).width


def _vaddr_for_index(set_index):
    assert 0 <= set_index < 256
    high = (set_index >> 6) & 0x3
    low = set_index & 0x3F
    return (high << 12) | (low << 6)


def _ora_addr_index(vaddr):
    folded = 0
    for bit in range(12, 48, 2):
        folded ^= (vaddr >> bit) & 0x3
    return (folded << 6) | ((vaddr >> 6) & 0x3F)


def _addr_for_index(set_index, tag=0):
    vaddr = _vaddr_for_index(set_index)
    assert _ora_addr_index(vaddr) == set_index
    return ((tag & ((1 << 36) - 1)) << 12) | (vaddr & 0xFFF)


def _bank_of(line_data, bank):
    return (line_data >> (16 * bank)) & 0xFFFF


def _atomic_window(line_data, word_idx):
    assert 0 <= word_idx < 8
    window = 0
    for offset in range(8):
        bank = 4 * word_idx + offset
        if bank < 32:
            window |= _bank_of(line_data, bank) << (16 * offset)
    return window


def _expand_byte_mask16(mask):
    expanded = 0
    for byte in range(16):
        if (mask >> byte) & 1:
            expanded |= 0xFF << (8 * byte)
    return expanded


def _cas_merge_line(old_line, cmd, word_idx, amo_mask, amo_data):
    if cmd == CAS_CMD["Q"]:
        base_bank = 8 * (word_idx // 2)
        byte_count = 16
        mask = amo_mask & 0xFFFF
        data = amo_data & ((1 << 128) - 1)
    else:
        base_bank = 4 * word_idx
        byte_count = 8
        mask = amo_mask & 0xFF
        data = amo_data & ((1 << 64) - 1)
    base_byte = 2 * base_bank
    new_line = old_line
    for byte in range(byte_count):
        if (mask >> byte) & 1:
            shift = 8 * (base_byte + byte)
            value = (data >> (8 * byte)) & 0xFF
            new_line = (new_line & ~(0xFF << shift)) | (value << shift)
    wmask = 0
    bank_count = 8 if cmd == CAS_CMD["Q"] else 4
    for bank in range(base_bank, base_bank + bank_count):
        wmask |= 1 << bank
    return new_line, wmask


def _merge_store_line(old_line, new_line, byte_mask):
    merged = 0
    for byte in range(64):
        if (byte_mask >> byte) & 1:
            value = (new_line >> (8 * byte)) & 0xFF
        else:
            value = (old_line >> (8 * byte)) & 0xFF
        merged |= value << (8 * byte)
    return merged


def _mask_banks(byte_mask):
    write_mask = 0
    full_mask = 0
    for bank in range(32):
        pair = (byte_mask >> (2 * bank)) & 0x3
        if pair:
            write_mask |= 1 << bank
        if pair == 0x3:
            full_mask |= 1 << bank
    return write_mask, write_mask & ~full_mask


def _amo_expected(old_line, cmd, word_idx, amo_data, amo_mask):
    word_shift = 64 * word_idx
    old_word = (old_line >> word_shift) & ((1 << 64) - 1)
    if cmd == CMD_M_XADD:
        new_word = (old_word + amo_data) & ((1 << 64) - 1)
    else:
        expanded = 0
        for byte in range(8):
            if (amo_mask >> byte) & 1:
                expanded |= 0xFF << (8 * byte)
        new_word = (old_word & ~expanded) | (amo_data & expanded)
    expected_line = (old_line & ~(((1 << 64) - 1) << word_shift)) | (
        new_word << word_shift
    )
    return expected_line, _atomic_window(old_line, word_idx)


def _probe_fields(*, addr, vaddr, probe_param, probe_need_data, id):
    return {
        "miss": 0,
        "miss_id": 0,
        "occupy_way": 0,
        "miss_fail_cause_evict_btot": 0,
        "probe": 1,
        "local_evict": 0,
        "local_evict_tag": 0,
        "local_evict_clean_only": 0,
        "local_evict_way_en": 0,
        "probe_param": probe_param,
        "probe_need_data": probe_need_data,
        "source": LOAD_SOURCE,
        "cmd": CMD_M_XRD,
        "vaddr": vaddr,
        "addr": addr,
        "store_data": 0,
        "store_mask": 0,
        "word_idx": 0,
        "amo_data": 0,
        "amo_mask": 0,
        "amo_cmp": 0,
        "replace": 0,
        "pf_source": 0,
        "access": 0,
        "id": id,
    }


def _refill_fields(
    *,
    addr,
    vaddr,
    cmd,
    source,
    miss_id,
    way,
    id,
    word_idx=0,
    amo_data=0,
    amo_mask=0,
    amo_cmp=0,
    pf_source=0,
    access=0,
    miss_fail_cause_evict_btot=0,
):
    return {
        "miss_id": miss_id,
        "occupy_way": 1 << way,
        "miss_fail_cause_evict_btot": miss_fail_cause_evict_btot,
        "source": source,
        "cmd": cmd,
        "vaddr": vaddr,
        "addr": addr,
        "word_idx": word_idx,
        "amo_data": amo_data,
        "amo_mask": amo_mask,
        "amo_cmp": amo_cmp,
        "pf_source": pf_source,
        "access": access,
        "id": id,
    }


async def _advance_to_completion(env, request, max_cycles=24):
    snapshots = []
    for _ in range(max_cycles):
        if request.completed:
            break
        snapshots.append(await env.cycle(1))
    assert request.completed, (
        f"{request.channel} request did not complete within {max_cycles} "
        f"cycles; observed responses={[r.kind for r in request.responses]!r}"
    )
    return snapshots


async def _advance_until_response(env, request, kind, max_cycles=16):
    snapshots = []
    for _ in range(max_cycles):
        snapshots.append(await env.cycle(1))
        if any(item.kind == kind for item in request.responses):
            return snapshots
    raise AssertionError(
        f"no {kind!r} response within {max_cycles} cycles; "
        f"observed={[item.kind for item in request.responses]!r}"
    )


async def _consume_responses(env, request):
    responses = []
    for _ in range(len(request.responses)):
        responses.append(await env.receive_response(timeout_cycles=1))
    return responses


def _find_snapshots(snapshots, key):
    return [snap for snap in snapshots if snap.get(key, 0)]


def _assert_index_read_observed(snapshots, expected_idx, *, require_tag=True):
    meta_reads = _find_snapshots(snapshots, "io_meta_read_valid")
    tag_reads = _find_snapshots(snapshots, "io_tag_read_valid")
    assert meta_reads, "no io_meta_read_valid snapshot observed"
    for snap in meta_reads:
        assert snap["io_meta_read_bits_idx"] == expected_idx
    if require_tag:
        assert tag_reads, "no io_tag_read_valid snapshot observed"
        for snap in tag_reads:
            assert snap["io_tag_read_bits_idx"] == expected_idx


# ---------------------------------------------------------------------------
# S-FP-001-STORE-HIT
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-FP-001-STORE-HIT")
async def test_random_store_hit_full_line(env, random_seed):
    rng = _rng(random_seed, 101)
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    coh = rng.choice((COH_TRUNK, COH_DIRTY))
    req_id = rng.getrandbits(_width(env, "io_store_req_bits_id"))
    old_line = rng.getrandbits(512)
    new_line = rng.getrandbits(512)
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, 0)
    env.preload_line(set_index, way, tag=0, coh=coh, data=old_line)
    await env.reset()

    request = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=MASK_ALL_ONES_64, id=req_id
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["store_hit_resp"]
    assert responses[0].id == req_id
    assert _find_snapshots(snapshots, "io_data_readline_valid") == []
    snap = responses[0].snapshot
    assert snap["io_store_hit_resp_valid"] == 1
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    for bank in range(32):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(new_line, bank)
    if coh == COH_TRUNK:
        assert snap["io_meta_write_valid"] == 1
        assert snap["io_meta_write_bits_idx"] == set_index
        assert snap["io_meta_write_bits_way_en"] == (1 << way)
        assert snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
    else:
        assert snap["io_meta_write_valid"] == 0
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_miss_req_valid"] == 0
    assert snap["io_store_replay_resp_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


# ---------------------------------------------------------------------------
# S-FP-002-STORE-MASK
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-FP-002-STORE-MASK")
async def test_random_store_mask_forms(env, random_seed):
    rng = _rng(random_seed, 102)
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    coh = rng.choice((COH_TRUNK, COH_DIRTY))
    req_id = rng.getrandbits(_width(env, "io_store_req_bits_id"))
    old_line = rng.getrandbits(512)
    new_line = rng.getrandbits(512)
    form_choice = rng.randrange(5)
    if form_choice == 0:
        byte_mask = MASK_ALL_ONES_64
    elif form_choice == 1:
        byte_mask = 0xFF << (8 * rng.randrange(8))
    elif form_choice == 2:
        byte_mask = 1 << rng.randrange(64)
    elif form_choice == 3:
        bank = rng.randrange(32)
        byte_mask = rng.choice((1, 2, 3)) << (2 * bank)
    else:
        byte_mask = rng.getrandbits(64) or 1
    assert byte_mask != 0
    expected_line = _merge_store_line(old_line, new_line, byte_mask)
    expected_wmask, expected_rmask = _mask_banks(byte_mask)
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, 0)
    env.preload_line(set_index, way, tag=0, coh=coh, data=old_line)
    await env.reset()

    request = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=byte_mask, id=req_id
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["store_hit_resp"]
    assert responses[0].id == req_id

    readlines = _find_snapshots(snapshots, "io_data_readline_valid")
    if expected_rmask:
        assert len(readlines) == 1
        rl = readlines[0]
        assert rl["io_data_readline_bits_rmask"] == expected_rmask
        assert rl["io_data_readline_bits_way"] == way
        assert rl["io_data_readline_bits_addr"] & 0x3F == 0
    else:
        assert readlines == []

    snap = responses[0].snapshot
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == expected_wmask
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    for bank in range(32):
        if expected_wmask & (1 << bank):
            assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
                expected_line, bank
            )
    assert snap["io_tag_write_valid"] == 0
    if coh == COH_TRUNK:
        assert snap["io_meta_write_valid"] == 1
        assert snap["io_meta_write_bits_idx"] == set_index
        assert snap["io_meta_write_bits_way_en"] == (1 << way)
        assert snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
    else:
        assert snap["io_meta_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


# ---------------------------------------------------------------------------
# S-FP-003-STORE-MISS
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-FP-003-STORE-MISS")
async def test_random_store_miss_fields(env, random_seed):
    rng = _rng(random_seed, 103)
    miss_reason = rng.choice(("tag_miss", "coh_no_permission"))
    set_index = rng.randrange(256)
    if miss_reason == "tag_miss":
        tag = rng.randrange(1, 1 << 36)
        await env.reset()
    else:
        tag = 0
        env.preload_line(
            set_index,
            rng.randrange(4),
            tag=0,
            coh=COH_BRANCH,
            data=rng.getrandbits(512),
        )
        await env.reset()
    req_id = rng.getrandbits(_width(env, "io_store_req_bits_id"))
    new_line = rng.getrandbits(512)
    byte_mask = (
        MASK_ALL_ONES_64 if rng.randrange(2) else (rng.getrandbits(64) or 1)
    )
    expected_full_overwrite = 1 if byte_mask == MASK_ALL_ONES_64 else 0
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)

    request = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=byte_mask, id=req_id
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["miss_req", "store_hit_resp"]
    miss_req, hit_resp = responses
    assert miss_req.cycle < hit_resp.cycle
    assert hit_resp.id == req_id
    handshakes = [
        snap
        for snap in _find_snapshots(snapshots, "io_miss_req_valid")
        if snap.get("io_miss_req_ready", 0)
    ]
    assert len(handshakes) == 1
    miss_snap = handshakes[0]
    assert miss_snap["io_miss_req_bits_addr"] == addr
    assert miss_snap["io_miss_req_bits_vaddr"] == vaddr
    assert miss_snap["io_miss_req_bits_store_data"] == new_line
    assert miss_snap["io_miss_req_bits_store_mask"] == byte_mask
    assert miss_snap["io_miss_req_bits_source"] == STORE_SOURCE
    assert miss_snap["io_miss_req_bits_cmd"] == CMD_M_XWR
    assert miss_snap["io_miss_req_bits_id"] == req_id
    assert (
        miss_snap["io_miss_req_bits_full_overwrite"] == expected_full_overwrite
    )
    for snap in snapshots:
        assert snap.get("io_data_write_valid", 0) == 0
        assert snap.get("io_meta_write_valid", 0) == 0
        assert snap.get("io_tag_write_valid", 0) == 0
    assert hit_resp.snapshot["io_store_hit_resp_valid"] == 1
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 2}


# ---------------------------------------------------------------------------
# S-FP-005-AMO-HIT
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-FP-005-AMO-HIT")
async def test_random_amo_hit(env, random_seed):
    rng = _rng(random_seed, 104)
    cmd = rng.choice((CMD_M_XADD, CMD_M_XCHG))
    if cmd == CMD_M_XADD:
        amo_mask = 0xFF
    else:
        amo_mask = rng.choice((0xFF, rng.randrange(1, 256)))
    word_idx = rng.randrange(8)
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    old_line = rng.getrandbits(512)
    amo_data = rng.getrandbits(64)
    expected_line, expected_window = _amo_expected(
        old_line, cmd, word_idx, amo_data, amo_mask
    )
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, 0)
    env.preload_line(set_index, way, tag=0, coh=COH_DIRTY, data=old_line)
    await env.reset()

    request = await env.send_atomic(
        cmd=cmd,
        vaddr=vaddr,
        addr=addr,
        word_idx=word_idx,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=0,
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["atomic_resp"]
    snap = responses[0].snapshot
    assert snap["io_atomic_resp_valid"] == 1
    assert snap["io_atomic_resp_bits_miss"] == 0
    assert snap["io_atomic_resp_bits_replay"] == 0
    assert snap["io_atomic_resp_bits_data"] == expected_window
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == (0xF << (4 * word_idx))
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    for bank in range(4 * word_idx, 4 * word_idx + 4):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
            expected_line, bank
        )
    for observed in snapshots:
        assert observed.get("io_tag_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


# ---------------------------------------------------------------------------
# S-FP-006-AMO-MISS-REFILL
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-FP-006-AMO-MISS-REFILL")
async def test_random_amo_miss_refill(env, random_seed):
    rng = _rng(random_seed, 105)
    cmd = rng.choice((CMD_M_XADD, CMD_M_XCHG))
    if cmd == CMD_M_XADD:
        amo_mask = 0xFF
    else:
        amo_mask = rng.choice((0xFF, rng.randrange(1, 256)))
    word_idx = rng.randrange(8)
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    tag = rng.randrange(1, 1 << 20)
    old_line = rng.getrandbits(512)
    amo_data = rng.getrandbits(64)
    expected_line, expected_window = _amo_expected(
        old_line, cmd, word_idx, amo_data, amo_mask
    )
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    miss_id = rng.getrandbits(_width(env, "io_refill_req_bits_miss_id"))
    refill_latency = rng.getrandbits(16)
    await env.reset()

    atomic = await env.send_atomic(
        cmd=cmd,
        vaddr=vaddr,
        addr=addr,
        word_idx=word_idx,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=0,
    )
    assert atomic.accepted is True
    atomic_snaps = await _advance_until_response(env, atomic, "miss_req")
    miss_resp = next(item for item in atomic.responses if item.kind == "miss_req")
    miss_snap = miss_resp.snapshot
    assert miss_snap["io_miss_req_valid"] == 1
    assert miss_snap["io_miss_req_ready"] == 1
    assert miss_snap["io_miss_req_bits_source"] == AMO_SOURCE
    assert miss_snap["io_miss_req_bits_cmd"] == cmd
    assert miss_snap["io_miss_req_bits_addr"] == addr
    assert miss_snap["io_miss_req_bits_vaddr"] == vaddr
    assert miss_snap["io_miss_req_bits_word_idx"] == word_idx
    assert miss_snap["io_miss_req_bits_amo_data"] == amo_data
    assert miss_snap["io_miss_req_bits_amo_mask"] == amo_mask
    assert miss_snap["io_miss_req_bits_amo_cmp"] == 0
    assert miss_snap["io_miss_req_bits_isBtoT"] == 0
    assert miss_snap["io_miss_req_bits_cancel"] == 0
    for snap in atomic_snaps:
        assert snap.get("io_atomic_resp_valid", 0) == 0
    assert atomic.completed is False

    env.set_control("replace_way", way)
    env.provide_refill_info(
        store_data=old_line,
        store_mask=MASK_ALL_ONES_64,
        miss_param=0,
        error_tl_denied=0,
        error_tl_corrupt=0,
        refill_latency=refill_latency,
    )
    refill = await env.send_refill(
        **_refill_fields(
            addr=addr,
            vaddr=vaddr,
            cmd=cmd,
            source=AMO_SOURCE,
            miss_id=miss_id,
            way=way,
            id=0,
            word_idx=word_idx,
            amo_data=amo_data,
            amo_mask=amo_mask,
            amo_cmp=0,
        )
    )
    assert refill.accepted is True
    refill_snaps = []
    for _ in range(24):
        if atomic.completed and refill.completed:
            break
        refill_snaps.append(await env.cycle(1))
    assert atomic.completed is True and refill.completed is True

    atomic_resp = next(item for item in atomic.responses if item.kind == "atomic_resp")
    refill_resp = next(item for item in refill.responses if item.kind == "s3_refill_resp")
    assert refill_resp.cycle <= atomic_resp.cycle
    snap = atomic_resp.snapshot
    assert snap["io_atomic_resp_valid"] == 1
    assert snap["io_atomic_resp_bits_miss"] == 0
    assert snap["io_atomic_resp_bits_replay"] == 0
    assert snap["io_atomic_resp_bits_data"] == expected_window
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    assert snap["io_data_write_dup_0_bits_addr"] == vaddr
    for bank in range(32):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
            expected_line, bank
        )
    assert snap["io_tag_write_valid"] == 1
    assert snap["io_tag_write_bits_idx"] == set_index
    assert snap["io_tag_write_bits_way_en"] == (1 << way)
    assert snap["io_tag_write_bits_tag"] == tag
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_idx"] == set_index
    assert snap["io_meta_write_bits_way_en"] == (1 << way)
    assert snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
    assert refill_resp.snapshot["io_mainpipe_info_s3_refill_resp"] == 1
    assert refill_resp.snapshot["io_mainpipe_info_s3_miss_id"] == miss_id
    for observed in refill_snaps:
        if observed.get("io_atomic_resp_valid", 0):
            assert not (
                observed.get("io_atomic_resp_bits_miss", 0) == 1
                and observed.get("io_atomic_resp_bits_replay", 0) == 0
            )
    assert [item.kind for item in atomic.responses] == ["miss_req", "atomic_resp"]
    assert [item.kind for item in refill.responses] == ["s3_refill_resp"]
    env.clear_control("replace_way")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 2, "completed": 2, "outstanding": 0, "responses": 3}


# ---------------------------------------------------------------------------
# S-FP-014-AMOCAS-MATCH / S-FP-014-AMOCAS-MISMATCH
# ---------------------------------------------------------------------------


def _random_cas_case(rng):
    width_name = rng.choice(("B", "H", "W", "D", "Q"))
    word_idx = rng.choice((0, 2, 4, 6)) if width_name == "Q" else rng.randrange(8)
    width_bytes = CAS_BYTES[width_name]
    amo_mask = (1 << width_bytes) - 1
    amo_data = rng.getrandbits(8 * width_bytes)
    old_line = rng.getrandbits(512)
    return width_name, word_idx, width_bytes, amo_mask, amo_data, old_line


@pytest.mark.random
@pytest.mark.scenario("S-FP-014-AMOCAS-MATCH")
async def test_random_amocas_match(env, random_seed):
    rng = _rng(random_seed, 106)
    width_name, word_idx, width_bytes, amo_mask, amo_data, old_line = (
        _random_cas_case(rng)
    )
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    cmd = CAS_CMD[width_name]
    old_window = _atomic_window(old_line, word_idx)
    expanded = _expand_byte_mask16(amo_mask)
    amo_cmp = old_window & expanded
    expected_line, expected_wmask = _cas_merge_line(
        old_line, cmd, word_idx, amo_mask, amo_data
    )
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, 0)
    env.preload_line(set_index, way, tag=0, coh=COH_DIRTY, data=old_line)
    await env.reset()

    request = await env.send_atomic(
        cmd=cmd,
        vaddr=vaddr,
        addr=addr,
        word_idx=word_idx,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=amo_cmp,
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["atomic_resp"]
    snap = responses[0].snapshot
    assert snap["io_atomic_resp_valid"] == 1
    assert snap["io_atomic_resp_bits_miss"] == 0
    assert snap["io_atomic_resp_bits_replay"] == 0
    assert snap["io_atomic_resp_bits_data"] == old_window
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == expected_wmask
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    for bank in range(32):
        if expected_wmask & (1 << bank):
            assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
                expected_line, bank
            )
    for observed in snapshots:
        assert observed.get("io_tag_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


@pytest.mark.random
@pytest.mark.scenario("S-FP-014-AMOCAS-MISMATCH")
async def test_random_amocas_mismatch(env, random_seed):
    rng = _rng(random_seed, 107)
    width_name, word_idx, width_bytes, amo_mask, amo_data, old_line = (
        _random_cas_case(rng)
    )
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    cmd = CAS_CMD[width_name]
    old_window = _atomic_window(old_line, word_idx)
    expanded = _expand_byte_mask16(amo_mask)
    match_cmp = old_window & expanded
    amo_cmp = match_cmp ^ (1 << rng.randrange(8 * width_bytes))
    assert (expanded & (amo_cmp ^ old_window)) != 0
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, 0)
    env.preload_line(set_index, way, tag=0, coh=COH_DIRTY, data=old_line)
    await env.reset()

    request = await env.send_atomic(
        cmd=cmd,
        vaddr=vaddr,
        addr=addr,
        word_idx=word_idx,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=amo_cmp,
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["atomic_resp"]
    snap = responses[0].snapshot
    assert snap["io_atomic_resp_valid"] == 1
    assert snap["io_atomic_resp_bits_miss"] == 0
    assert snap["io_atomic_resp_bits_replay"] == 0
    assert snap["io_atomic_resp_bits_data"] == old_window
    assert snap["io_data_write_valid"] == 0
    for observed in snapshots:
        assert observed.get("io_data_write_valid", 0) == 0
        assert observed.get("io_tag_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


# ---------------------------------------------------------------------------
# S-FP-007-PROBE-DIRTY / CLEAN-DATA / WB-BACKPRESSURE, S-FP-008-PROBE-MISS
# ---------------------------------------------------------------------------


async def _run_random_probe_hit(env, rng, coh_choices):
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    old_coh = rng.choice(coh_choices)
    params = (PROBE_TO_B, PROBE_TO_N) if old_coh == COH_BRANCH else (
        PROBE_TO_T,
        PROBE_TO_B,
        PROBE_TO_N,
    )
    probe_param = rng.choice(params)
    probe_need_data = rng.randrange(2)
    line_data = rng.getrandbits(512)
    req_id = rng.randrange(64)
    new_coh, wb_param = PROBE_TRANSITIONS[(old_coh, probe_param)]
    expected_has_data = 1 if (old_coh == COH_DIRTY or probe_need_data == 1) else 0
    expect_meta = 1 if new_coh != old_coh else 0
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, 0)
    env.preload_line(set_index, way, tag=0, coh=old_coh, data=line_data)
    await env.reset()

    fields = _probe_fields(
        addr=addr,
        vaddr=vaddr,
        probe_param=probe_param,
        probe_need_data=probe_need_data,
        id=req_id,
    )
    request = await env.send_probe(**fields)
    assert request.accepted is True
    await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    by_kind = {item.kind: item for item in responses}
    assert sorted(by_kind) == ["probe_resp", "wb"]
    assert by_kind["wb"].cycle == by_kind["probe_resp"].cycle
    snap = by_kind["wb"].snapshot
    assert snap["io_wb_valid"] == 1 and snap["io_wb_ready"] == 1
    assert snap["io_wb_bits_param"] == wb_param
    assert snap["io_wb_bits_voluntary"] == 0
    assert snap["io_wb_bits_hasData"] == expected_has_data
    if expected_has_data:
        assert snap["io_wb_bits_data"] == line_data
    assert snap["io_wb_bits_addr"] == addr
    assert snap["io_wb_bits_corrupt"] == 0
    assert snap["io_meta_write_valid"] == expect_meta
    if expect_meta:
        assert snap["io_meta_write_bits_idx"] == set_index
        assert snap["io_meta_write_bits_way_en"] == (1 << way)
        assert snap["io_meta_write_bits_meta_coh_state"] == new_coh
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_data_write_valid"] == 0
    assert by_kind["probe_resp"].snapshot["io_probe_resp_valid"] == 1
    assert by_kind["probe_resp"].snapshot["io_probe_resp_bits_replay"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 2}


@pytest.mark.random
@pytest.mark.scenario("S-FP-007-PROBE-DIRTY")
async def test_random_probe_dirty(env, random_seed):
    rng = _rng(random_seed, 108)
    await _run_random_probe_hit(env, rng, (COH_DIRTY,))


@pytest.mark.random
@pytest.mark.scenario("S-FP-007-PROBE-CLEAN-DATA")
async def test_random_probe_clean_data(env, random_seed):
    rng = _rng(random_seed, 109)
    await _run_random_probe_hit(env, rng, (COH_TRUNK, COH_BRANCH))


@pytest.mark.random
@pytest.mark.scenario("S-FP-008-PROBE-MISS")
async def test_random_probe_miss(env, random_seed):
    rng = _rng(random_seed, 110)
    set_index = rng.randrange(256)
    tag = rng.randrange(1, 1 << 36)
    probe_param = rng.choice((PROBE_TO_T, PROBE_TO_B, PROBE_TO_N))
    probe_need_data = rng.randrange(2)
    req_id = rng.randrange(64)
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    await env.reset()

    request = await env.send_probe(
        **_probe_fields(
            addr=addr,
            vaddr=vaddr,
            probe_param=probe_param,
            probe_need_data=probe_need_data,
            id=req_id,
        )
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    by_kind = {item.kind: item for item in responses}
    assert sorted(by_kind) == ["probe_resp", "wb"]
    snap = by_kind["wb"].snapshot
    assert snap["io_wb_bits_param"] == WB_PARAM_NTO_N
    assert snap["io_wb_bits_hasData"] == 0
    assert snap["io_wb_bits_voluntary"] == 0
    assert snap["io_wb_bits_addr"] == addr
    assert snap["io_wb_bits_corrupt"] == 0
    assert snap["io_meta_write_valid"] == 0
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_data_write_valid"] == 0
    assert by_kind["probe_resp"].snapshot["io_probe_resp_valid"] == 1
    for observed in snapshots:
        assert observed.get("io_meta_write_valid", 0) == 0
        assert observed.get("io_tag_write_valid", 0) == 0
        assert observed.get("io_data_write_valid", 0) == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 2}


# ---------------------------------------------------------------------------
# S-FP-009-REFILL-LOAD / STORE, S-FP-010-ERROR-FLAG
# ---------------------------------------------------------------------------


async def _run_random_refill_install(env, rng, kind, error_denied, error_corrupt):
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    tag = rng.getrandbits(36)
    line_data = rng.getrandbits(512)
    pf_source = rng.getrandbits(_width(env, "io_refill_req_bits_pf_source"))
    access = rng.getrandbits(_width(env, "io_refill_req_bits_access"))
    refill_latency = rng.getrandbits(16)
    miss_id = rng.getrandbits(_width(env, "io_refill_req_bits_miss_id"))
    req_id = rng.getrandbits(_width(env, "io_refill_req_bits_id"))
    if kind == "load":
        cmd, source, expected_coh = CMD_M_XRD, LOAD_SOURCE, COH_TRUNK
    else:
        cmd, source, expected_coh = CMD_M_XWR, STORE_SOURCE, COH_DIRTY
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    await env.reset()
    env.set_control("replace_way", way)
    env.provide_refill_info(
        store_data=line_data,
        store_mask=MASK_ALL_ONES_64,
        miss_param=0,
        error_tl_denied=error_denied,
        error_tl_corrupt=error_corrupt,
        refill_latency=refill_latency,
    )
    fields = _refill_fields(
        addr=addr,
        vaddr=vaddr,
        cmd=cmd,
        source=source,
        miss_id=miss_id,
        way=way,
        id=req_id,
        pf_source=pf_source,
        access=access,
    )
    request = await env.send_refill(**fields)
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["s3_refill_resp"]
    assert responses[0].id == miss_id
    snap = responses[0].snapshot
    assert snap["io_mainpipe_info_s3_refill_resp"] == 1
    assert snap["io_mainpipe_info_s3_miss_id"] == miss_id
    assert snap["io_tag_write_valid"] == 1
    assert snap["io_tag_write_bits_idx"] == set_index
    assert snap["io_tag_write_bits_way_en"] == (1 << way)
    assert snap["io_tag_write_bits_tag"] == tag
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    for bank in range(32):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(line_data, bank)
    assert snap["io_prefetch_flag_write_valid"] == 1
    assert snap["io_prefetch_flag_write_bits_idx"] == set_index
    assert snap["io_prefetch_flag_write_bits_way_en"] == (1 << way)
    assert snap["io_prefetch_flag_write_bits_source"] == pf_source
    assert snap["io_access_flag_write_valid"] == 1
    assert snap["io_access_flag_write_bits_idx"] == set_index
    assert snap["io_access_flag_write_bits_way_en"] == (1 << way)
    assert snap["io_access_flag_write_bits_flag"] == access
    assert snap["io_latency_flag_write_valid"] == 1
    assert snap["io_latency_flag_write_bits_idx"] == set_index
    assert snap["io_latency_flag_write_bits_way_en"] == (1 << way)
    assert snap["io_latency_flag_write_bits_latency"] == refill_latency
    assert snap["io_error_flag_write_valid"] == 1
    assert snap["io_error_flag_write_bits_idx"] == set_index
    assert snap["io_error_flag_write_bits_way_en"] == (1 << way)
    assert snap["io_error_flag_write_bits_error_tl_denied"] == error_denied
    assert snap["io_error_flag_write_bits_error_tl_corrupt"] == error_corrupt
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_idx"] == set_index
    assert snap["io_meta_write_bits_way_en"] == (1 << way)
    assert snap["io_meta_write_bits_meta_coh_state"] == expected_coh
    env.clear_control("replace_way")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


@pytest.mark.random
@pytest.mark.scenario("S-FP-009-REFILL-LOAD")
async def test_random_refill_load(env, random_seed):
    rng = _rng(random_seed, 111)
    await _run_random_refill_install(env, rng, "load", 0, 0)


@pytest.mark.random
@pytest.mark.scenario("S-FP-009-REFILL-STORE")
async def test_random_refill_store(env, random_seed):
    rng = _rng(random_seed, 112)
    await _run_random_refill_install(env, rng, "store", 0, 0)


@pytest.mark.random
@pytest.mark.scenario("S-FP-010-ERROR-FLAG")
async def test_random_refill_error_flag(env, random_seed):
    rng = _rng(random_seed, 113)
    kind = rng.choice(("load", "store"))
    error_denied, error_corrupt = rng.choice(((1, 0), (0, 1), (0, 0)))
    await _run_random_refill_install(env, rng, kind, error_denied, error_corrupt)


# ---------------------------------------------------------------------------
# S-FP-011-PREFETCH-HIT / S-FP-011-PREFETCH-MISS
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-FP-011-PREFETCH-HIT")
async def test_random_prefetch_hit(env, random_seed):
    rng = _rng(random_seed, 114)
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    line_data = rng.getrandbits(512)
    pf_source_value = rng.getrandbits(
        _width(env, "io_prefetch_req_bits_pf_source_value")
    )
    vaddr = _vaddr_for_index(set_index)
    paddr = _addr_for_index(set_index, 0)
    env.preload_line(set_index, way, tag=0, coh=COH_TRUNK, data=line_data)
    await env.reset()

    request = await env.send_prefetch(
        paddr=paddr, vaddr=vaddr, pf_source_value=pf_source_value
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["access_flag_write"]
    snap = responses[0].snapshot
    assert snap["io_access_flag_write_valid"] == 1
    assert snap["io_access_flag_write_bits_idx"] == set_index
    assert snap["io_access_flag_write_bits_way_en"] == (1 << way)
    assert snap["io_access_flag_write_bits_flag"] == 1
    for observed in snapshots:
        assert observed.get("io_tag_write_valid", 0) == 0
        assert observed.get("io_data_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
        assert not (
            observed.get("io_miss_req_valid", 0)
            and observed.get("io_miss_req_ready", 0)
        )
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


@pytest.mark.random
@pytest.mark.scenario("S-FP-011-PREFETCH-MISS")
async def test_random_prefetch_miss(env, random_seed):
    rng = _rng(random_seed, 115)
    set_index = rng.randrange(256)
    tag = rng.randrange(1, 1 << 36)
    line_data = rng.getrandbits(512)
    pf_source_value = rng.getrandbits(
        _width(env, "io_prefetch_req_bits_pf_source_value")
    )
    way = rng.randrange(4)
    miss_id = rng.getrandbits(_width(env, "io_refill_req_bits_miss_id"))
    req_id = rng.getrandbits(_width(env, "io_refill_req_bits_id"))
    access = rng.getrandbits(_width(env, "io_refill_req_bits_access"))
    refill_latency = rng.getrandbits(16)
    vaddr = _vaddr_for_index(set_index)
    paddr = _addr_for_index(set_index, tag)
    await env.reset()

    prefetch = await env.send_prefetch(
        paddr=paddr, vaddr=vaddr, pf_source_value=pf_source_value
    )
    assert prefetch.accepted is True
    snapshots = await _advance_to_completion(env, prefetch)
    responses = await _consume_responses(env, prefetch)
    assert [item.kind for item in responses] == ["miss_req"]
    handshakes = [
        snap
        for snap in _find_snapshots(snapshots, "io_miss_req_valid")
        if snap.get("io_miss_req_ready", 0)
    ]
    assert len(handshakes) == 1
    miss_snap = handshakes[0]
    assert miss_snap["io_miss_req_bits_source"] == PREFETCH_SOURCE
    assert miss_snap["io_miss_req_bits_cmd"] == CMD_M_PFR
    assert miss_snap["io_miss_req_bits_pf_source"] == pf_source_value
    assert miss_snap["io_miss_req_bits_addr"] == paddr
    assert miss_snap["io_miss_req_bits_vaddr"] == vaddr
    for observed in snapshots:
        assert observed.get("io_data_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
        assert observed.get("io_tag_write_valid", 0) == 0

    env.set_control("replace_way", way)
    env.provide_refill_info(
        store_data=line_data,
        store_mask=MASK_ALL_ONES_64,
        miss_param=0,
        error_tl_denied=0,
        error_tl_corrupt=0,
        refill_latency=refill_latency,
    )
    refill = await env.send_refill(
        **_refill_fields(
            addr=paddr,
            vaddr=vaddr,
            cmd=CMD_M_PFR,
            source=PREFETCH_SOURCE,
            miss_id=miss_id,
            way=way,
            id=req_id,
            pf_source=pf_source_value,
            access=access,
        )
    )
    assert refill.accepted is True
    await _advance_to_completion(env, refill)
    refill_responses = await _consume_responses(env, refill)
    assert [item.kind for item in refill_responses] == ["s3_refill_resp"]
    refill_snap = refill_responses[0].snapshot
    assert refill_snap["io_prefetch_flag_write_valid"] == 1
    assert refill_snap["io_prefetch_flag_write_bits_source"] == pf_source_value
    assert refill_snap["io_access_flag_write_valid"] == 1
    assert refill_snap["io_access_flag_write_bits_flag"] == access
    assert refill_snap["io_meta_write_bits_meta_coh_state"] == COH_TRUNK
    assert refill_snap["io_tag_write_bits_tag"] == tag
    assert refill_snap["io_tag_write_bits_idx"] == set_index
    assert refill_snap["io_tag_write_bits_way_en"] == (1 << way)
    for bank in range(32):
        assert refill_snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
            line_data, bank
        )
    env.clear_control("replace_way")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 2, "completed": 2, "outstanding": 0, "responses": 2}


# ---------------------------------------------------------------------------
# S-FP-012-ADDR-WAY
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-FP-012-ADDR-WAY")
async def test_random_addr_way(env, random_seed):
    rng = _rng(random_seed, 116)
    kind = rng.choice(("store", "amo", "refill"))
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    tag = 0 if kind != "refill" else rng.getrandbits(36)
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    expected_idx = _ora_addr_index(vaddr)
    assert expected_idx == set_index
    old_line = rng.getrandbits(512)
    await env.reset()

    if kind == "store":
        req_id = rng.getrandbits(_width(env, "io_store_req_bits_id"))
        new_line = rng.getrandbits(512)
        env.preload_line(set_index, way, tag=0, coh=COH_DIRTY, data=old_line)
        request = await env.send_store(
            addr=addr,
            vaddr=vaddr,
            data=new_line,
            mask=MASK_ALL_ONES_64,
            id=req_id,
        )
        accept_snap = env.last_snapshot
        assert request.accepted is True
        snapshots = [accept_snap] + await _advance_to_completion(env, request)
        _assert_index_read_observed(snapshots, expected_idx)
        responses = await _consume_responses(env, request)
        assert [item.kind for item in responses] == ["store_hit_resp"]
        assert responses[0].id == req_id
        snap = responses[0].snapshot
        assert snap["io_data_write_valid"] == 1
        assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
        assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
        assert snap["io_data_write_dup_0_bits_addr"] == vaddr
        for bank in range(32):
            assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
                new_line, bank
            )
        assert snap["io_tag_write_valid"] == 0
        assert snap["io_meta_write_valid"] == 0
        replace_snaps = _find_snapshots(snapshots, "io_replace_access_valid")
        assert replace_snaps
        for observed in replace_snaps:
            assert observed["io_replace_access_bits_set"] == expected_idx
            assert observed["io_replace_access_bits_way"] == way
    elif kind == "amo":
        old_word = old_line & ((1 << 64) - 1)
        amo_data = rng.getrandbits(64)
        expected_word = (old_word + amo_data) & ((1 << 64) - 1)
        env.preload_line(set_index, way, tag=0, coh=COH_DIRTY, data=old_line)
        request = await env.send_atomic(
            cmd=CMD_M_XADD,
            vaddr=vaddr,
            addr=addr,
            word_idx=0,
            amo_data=amo_data,
            amo_mask=0xFF,
            amo_cmp=0,
        )
        accept_snap = env.last_snapshot
        assert request.accepted is True
        snapshots = [accept_snap] + await _advance_to_completion(env, request)
        _assert_index_read_observed(snapshots, expected_idx)
        responses = await _consume_responses(env, request)
        assert [item.kind for item in responses] == ["atomic_resp"]
        snap = responses[0].snapshot
        assert snap["io_atomic_resp_bits_data"] == _atomic_window(old_line, 0)
        assert snap["io_data_write_valid"] == 1
        assert snap["io_data_write_bits_wmask"] == 0xF
        assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
        assert snap["io_data_write_dup_0_bits_addr"] == vaddr
        for bank in range(4):
            assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
                expected_word, bank
            )
        assert snap["io_tag_write_valid"] == 0
        assert snap["io_meta_write_valid"] == 0
        replace_snaps = _find_snapshots(snapshots, "io_replace_access_valid")
        assert replace_snaps
        for observed in replace_snaps:
            assert observed["io_replace_access_bits_set"] == expected_idx
            assert observed["io_replace_access_bits_way"] == way
    else:
        line_data = rng.getrandbits(512)
        pf_source = rng.getrandbits(_width(env, "io_refill_req_bits_pf_source"))
        access = rng.getrandbits(_width(env, "io_refill_req_bits_access"))
        miss_id = rng.getrandbits(_width(env, "io_refill_req_bits_miss_id"))
        req_id = rng.getrandbits(_width(env, "io_refill_req_bits_id"))
        env.set_control("replace_way", way)
        env.provide_refill_info(
            store_data=line_data,
            store_mask=MASK_ALL_ONES_64,
            miss_param=0,
            error_tl_denied=0,
            error_tl_corrupt=0,
            refill_latency=rng.getrandbits(16),
        )
        request = await env.send_refill(
            **_refill_fields(
                addr=addr,
                vaddr=vaddr,
                cmd=CMD_M_XRD,
                source=LOAD_SOURCE,
                miss_id=miss_id,
                way=way,
                id=req_id,
                pf_source=pf_source,
                access=access,
            )
        )
        accept_snap = env.last_snapshot
        assert request.accepted is True
        snapshots = [accept_snap] + await _advance_to_completion(env, request)
        _assert_index_read_observed(snapshots, expected_idx)
        responses = await _consume_responses(env, request)
        assert [item.kind for item in responses] == ["s3_refill_resp"]
        assert responses[0].id == miss_id
        snap = responses[0].snapshot
        assert snap["io_tag_write_valid"] == 1
        assert snap["io_tag_write_bits_idx"] == expected_idx
        assert snap["io_tag_write_bits_way_en"] == (1 << way)
        assert snap["io_tag_write_bits_tag"] == tag
        assert snap["io_meta_write_valid"] == 1
        assert snap["io_meta_write_bits_idx"] == expected_idx
        assert snap["io_meta_write_bits_way_en"] == (1 << way)
        assert snap["io_meta_write_bits_meta_coh_state"] == COH_TRUNK
        assert snap["io_data_write_valid"] == 1
        assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
        assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
        assert snap["io_data_write_dup_0_bits_addr"] == vaddr
        for bank in range(32):
            assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
                line_data, bank
            )
        replace_snaps = _find_snapshots(snapshots, "io_replace_access_valid")
        assert replace_snaps
        for observed in replace_snaps:
            assert observed["io_replace_access_bits_set"] == expected_idx
            assert observed["io_replace_access_bits_way"] == way
        env.clear_control("replace_way")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}


# ---------------------------------------------------------------------------
# S-FP-018-SET-CONFLICT
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-FP-018-SET-CONFLICT")
async def test_random_set_conflict(env, random_seed):
    rng = _rng(random_seed, 117)
    set_index = rng.randrange(256)
    way = rng.randrange(4)
    coh = rng.choice((COH_TRUNK, COH_DIRTY))
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, 0)
    old_line = rng.getrandbits(512)
    line1 = rng.getrandbits(512)
    line2 = rng.getrandbits(512)
    id_width = _width(env, "io_store_req_bits_id")
    id1 = rng.getrandbits(id_width)
    id2 = rng.getrandbits(id_width)
    while id2 == id1:
        id2 = rng.getrandbits(id_width)
    env.preload_line(set_index, way, tag=0, coh=coh, data=old_line)
    await env.reset()

    first = await env.send_store(
        addr=addr, vaddr=vaddr, data=line1, mask=MASK_ALL_ONES_64, id=id1
    )
    assert first.accepted is True
    second = env.offer_store(
        addr=addr, vaddr=vaddr, data=line2, mask=MASK_ALL_ONES_64, id=id2
    )
    assert second.offered is True

    snapshots = []
    for _ in range(32):
        if first.completed and second.completed:
            break
        snapshots.append(await env.cycle(1))
    assert first.completed is True and second.completed is True
    assert second.accepted is True
    assert second.accepted_cycle > first.accepted_cycle
    stalled_ready = [
        snap for snap in snapshots if snap.get("io_store_req_ready", 0) == 0
    ]
    assert stalled_ready, "store_req_ready never dropped while skid was occupied"
    responses = await _consume_responses(env, first)
    responses += await _consume_responses(env, second)
    assert [item.kind for item in responses] == [
        "store_hit_resp",
        "store_hit_resp",
    ]
    assert [item.id for item in responses] == [id1, id2]
    assert responses[0].cycle < responses[1].cycle
    write_snaps = [
        snap for snap in snapshots if snap.get("io_data_write_valid", 0) == 1
    ]
    assert len(write_snaps) == 2
    for index, (write_snap, expected_line) in enumerate(
        zip(write_snaps, (line1, line2))
    ):
        assert write_snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
        assert write_snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
        assert write_snap["io_data_write_dup_0_bits_addr"] == vaddr
        for bank in range(32):
            assert write_snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
                expected_line, bank
            )
        assert write_snap["io_tag_write_valid"] == 0
        if index == 0:
            if coh == COH_TRUNK:
                assert write_snap["io_meta_write_valid"] == 1
                assert write_snap["io_meta_write_bits_idx"] == set_index
                assert write_snap["io_meta_write_bits_way_en"] == (1 << way)
                assert write_snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
            else:
                assert write_snap["io_meta_write_valid"] == 0
        else:
            assert write_snap["io_meta_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 2, "completed": 2, "outstanding": 0, "responses": 2}
