"""Real-DUT scenario tests for active MainPipe verification scenarios (stage 14.1).

This module replaces the stage-13 placeholders with env-driven transactions and
independent expectations for the nine active scenarios not covered by
tests/test_basic_api.py:

* S-FP-006-AMO-MISS-REFILL
* S-FP-006-AMO-REPLAY
* S-FP-014-AMOCAS-MATCH
* S-FP-014-AMOCAS-MISMATCH
* S-FP-007-WB-BACKPRESSURE
* S-FP-012-ADDR-WAY
* S-FP-015-BTOT-GROW
* S-FP-015-BTOT-SATURATE
* S-FP-018-SET-CONFLICT

All stimulus is submitted through env.send_*/offer_*; every check compares
same-cycle full-channel snapshots against independent models.  Candidate
numeric encodings remain inferred/open (document_mode=derive): coh 0..3,
probe_param 0..2, store source=1/cmd=1, AMO source=2, load source=0,
prefetch source=3/cmd=2, CAS command map {B:0x1A,H:0x1B,W:0x1C,D:0x1D,Q:0x18},
and ORA-ADDR hash = XOR of 2-bit slices of vaddr[47:12] concatenated with
vaddr[11:6].  No expected value is read from DUT outputs.
"""

import pytest

# Independent candidate semantic tables.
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

# Candidate inferred CAS command codes (OPEN-05): Q is the 16B form, the
# remaining four are the 1/2/4/8B forms; the RTL treats B/H/W/D as 8B-aligned
# bank groups with byte width carried by amo_mask.
CAS_CMD = {
    "B": 0x1A,
    "H": 0x1B,
    "W": 0x1C,
    "D": 0x1D,
    "Q": 0x18,
}
CAS_BYTES = {"B": 1, "H": 2, "W": 4, "D": 8, "Q": 16}

MASK_ALL_ONES_64 = (1 << 64) - 1


def _vaddr_for_index(set_index):
    """Encode a vaddr whose independent ORA-ADDR index is set_index.

    ORA-ADDR candidate: idx = (hash(vaddr[47:12]) << 6) | vaddr[11:6], with
    hash = XOR of all 2-bit slices of vaddr[47:12].  Setting only bits
    vaddr[13:12] to the desired high hash bits keeps the encoding simple and
    explicit; this is an inferred candidate function (OPEN-05).
    """
    assert 0 <= set_index < 256
    high = (set_index >> 6) & 0x3
    low = set_index & 0x3F
    return (high << 12) | (low << 6)


def _ora_addr_index(vaddr):
    """Independent ORA-ADDR index decomposition (candidate, OPEN-05)."""
    folded = 0
    for bit in range(12, 48, 2):
        folded ^= (vaddr >> bit) & 0x3
    return (folded << 6) | ((vaddr >> 6) & 0x3F)


def _addr_for_index(set_index, tag=0):
    vaddr = _vaddr_for_index(set_index)
    assert _ora_addr_index(vaddr) == set_index
    return ((tag & ((1 << 36) - 1)) << 12) | (vaddr & 0xFFF)


def _line_from_bytes(values):
    data = 0
    for index, value in enumerate(values):
        data |= (value & 0xFF) << (8 * index)
    return data


def _bank_of(line_data, bank):
    return (line_data >> (16 * bank)) & 0xFFFF


def _atomic_window(line_data, word_idx):
    """16B window = 8 consecutive 16-bit banks starting at 4*word_idx.

    word_idx is the 8B word index; the window holds the target word plus the
    following word (zero-padded past the end of the 64B line).
    """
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
    """Independent ORA-ALU CAS write model.

    Returns (new_line, wmask).  For Q (16B) the target window is 16B aligned at
    quad_word_idx; for B/H/W/D the target 8B word is word_idx*8 bytes and the
    low 8 bits of amo_mask select bytes of that word.  Unmasked bytes keep the
    old line values.
    """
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


async def _advance_to_completion(env, request, max_cycles=32):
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


async def _drain(env, expected_kinds):
    seen = []
    for expected in expected_kinds:
        response = await env.receive_response(timeout_cycles=1, kind=expected)
        seen.append(response.kind)
    assert seen == expected_kinds


def _find_snapshots(snapshots, key):
    return [snap for snap in snapshots if snap.get(key, 0)]


def _assert_no_writes(snapshots, *, data=False, meta=False, tag=False):
    for snap in snapshots:
        if not data:
            assert snap.get("io_data_write_valid", 0) == 0
        if not meta:
            assert snap.get("io_meta_write_valid", 0) == 0
        if not tag:
            assert snap.get("io_tag_write_valid", 0) == 0


def _assert_index_read_observed(snapshots, expected_idx, *, require_tag=True):
    """Every observed S0/S1 meta/tag read must use the ORA-ADDR index."""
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
# S-FP-006-AMO-MISS-REFILL
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-006-AMO-MISS-REFILL")
async def test_amo_miss_refill_completes_unique_response(env):
    set_index, way, tag = 22, 1, 0x12
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    old_line = _line_from_bytes([(index * 7 + 0x11) & 0xFF for index in range(64)])
    old_word = old_line & ((1 << 64) - 1)
    amo_data = 0x345
    amo_mask = 0xFF
    expected_word = (old_word + amo_data) & ((1 << 64) - 1)
    expected_line = (old_line & ~((1 << 64) - 1)) | expected_word
    expected_window = _atomic_window(old_line, 0)
    await env.reset()

    atomic = await env.send_atomic(
        cmd=CMD_M_XADD,
        vaddr=vaddr,
        addr=addr,
        word_idx=0,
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
    assert miss_snap["io_miss_req_bits_cmd"] == CMD_M_XADD
    assert miss_snap["io_miss_req_bits_addr"] == addr
    assert miss_snap["io_miss_req_bits_vaddr"] == vaddr
    assert miss_snap["io_miss_req_bits_word_idx"] == 0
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
        refill_latency=0x40,
    )
    refill = await env.send_refill(
        **_refill_fields(
            addr=addr,
            vaddr=vaddr,
            cmd=CMD_M_XADD,
            source=AMO_SOURCE,
            miss_id=6,
            way=way,
            id=0,
            word_idx=0,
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
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(expected_line, bank)
    assert snap["io_tag_write_valid"] == 1
    assert snap["io_tag_write_bits_idx"] == set_index
    assert snap["io_tag_write_bits_way_en"] == (1 << way)
    assert snap["io_tag_write_bits_tag"] == tag
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_idx"] == set_index
    assert snap["io_meta_write_bits_way_en"] == (1 << way)
    assert snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
    assert refill_resp.snapshot["io_mainpipe_info_s3_refill_resp"] == 1
    assert refill_resp.snapshot["io_mainpipe_info_s3_miss_id"] == 6

    for observed in refill_snaps:
        if observed.get("io_atomic_resp_valid", 0):
            assert not (
                observed.get("io_atomic_resp_bits_miss", 0) == 1
                and observed.get("io_atomic_resp_bits_replay", 0) == 0
            )
    assert [item.kind for item in atomic.responses] == ["miss_req", "atomic_resp"]
    assert [item.kind for item in refill.responses] == ["s3_refill_resp"]
    await _drain(env, ["miss_req", "s3_refill_resp", "atomic_resp"])
    env.clear_control("replace_way")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {
        "accepted": 2,
        "completed": 2,
        "outstanding": 0,
        "responses": 3,
    }
    env.sample_coverage(
        "atomic",
        {
            "outcome": "amo_miss_refill",
            "amo_cmd": "add",
            "cas_width": None,
            "word_idx": 0,
            "mask_form": "full",
            "replay_cause": None,
            "write_enable": 1,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-006-AMO-REPLAY
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-006-AMO-REPLAY")
@pytest.mark.parametrize("cause", ["miss_ready_low", "wbq_block"])
async def test_amo_replay_then_retry_completes(env, cause):
    set_index, way, tag = 23, 2, 0x34
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    old_line = _line_from_bytes([(index * 9 + 0x21) & 0xFF for index in range(64)])
    old_word = old_line & ((1 << 64) - 1)
    amo_data = 0x111
    amo_mask = 0xFF
    expected_word = (old_word + amo_data) & ((1 << 64) - 1)
    expected_line = (old_line & ~((1 << 64) - 1)) | expected_word
    expected_window = _atomic_window(old_line, 0)
    if cause == "miss_ready_low":
        env.set_control("miss_req_ready", 0)
    else:
        env.set_control("wbq_block_miss_req", 1)
    await env.reset()

    first = await env.send_atomic(
        cmd=CMD_M_XADD,
        vaddr=vaddr,
        addr=addr,
        word_idx=0,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=0,
    )
    assert first.accepted is True
    first_snaps = await _advance_to_completion(env, first)
    replay_resp = next(item for item in first.responses if item.kind == "atomic_resp")
    replay_snap = replay_resp.snapshot
    assert replay_snap["io_atomic_resp_valid"] == 1
    assert replay_snap["io_atomic_resp_bits_miss"] == 1
    assert replay_snap["io_atomic_resp_bits_replay"] == 1
    assert replay_snap["io_atomic_resp_bits_data"] == 0
    assert replay_snap["io_atomic_resp_bits_source"] == AMO_SOURCE
    # Replay outcome observed and compared; sampled before the forbidden
    # miss_req-handshake check so a DUT side-effect bug cannot hide it.
    env.sample_coverage(
        "atomic",
        {
            "outcome": "amo_replay",
            "amo_cmd": "add",
            "cas_width": None,
            "word_idx": 0,
            "mask_form": "full",
            "replay_cause": cause,
            "write_enable": 0,
        },
    )
    for observed in first_snaps:
        assert not (
            observed.get("io_miss_req_valid", 0)
            and observed.get("io_miss_req_ready", 0)
        )
        assert observed.get("io_data_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
        assert observed.get("io_tag_write_valid", 0) == 0
        if observed.get("io_atomic_resp_valid", 0):
            assert not (
                observed.get("io_atomic_resp_bits_miss", 0) == 1
                and observed.get("io_atomic_resp_bits_replay", 0) == 0
            )
    assert [item.kind for item in first.responses] == ["atomic_resp"]

    env.clear_control("miss_req_ready")
    env.clear_control("wbq_block_miss_req")
    retry = await env.send_atomic(
        cmd=CMD_M_XADD,
        vaddr=vaddr,
        addr=addr,
        word_idx=0,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=0,
    )
    assert retry.accepted is True
    retry_snaps = await _advance_until_response(env, retry, "miss_req")
    retry_miss = next(item for item in retry.responses if item.kind == "miss_req")
    assert retry_miss.snapshot["io_miss_req_valid"] == 1
    assert retry_miss.snapshot["io_miss_req_bits_source"] == AMO_SOURCE
    assert retry_miss.snapshot["io_miss_req_bits_cmd"] == CMD_M_XADD
    for observed in retry_snaps:
        assert observed.get("io_atomic_resp_valid", 0) == 0
    assert retry.completed is False

    env.set_control("replace_way", way)
    env.provide_refill_info(
        store_data=old_line,
        store_mask=MASK_ALL_ONES_64,
        miss_param=0,
        error_tl_denied=0,
        error_tl_corrupt=0,
        refill_latency=0x41,
    )
    refill = await env.send_refill(
        **_refill_fields(
            addr=addr,
            vaddr=vaddr,
            cmd=CMD_M_XADD,
            source=AMO_SOURCE,
            miss_id=7,
            way=way,
            id=0,
            word_idx=0,
            amo_data=amo_data,
            amo_mask=amo_mask,
            amo_cmp=0,
        )
    )
    assert refill.accepted is True
    for _ in range(24):
        if retry.completed and refill.completed:
            break
        await env.cycle(1)
    assert retry.completed is True and refill.completed is True
    retry_resp = next(item for item in retry.responses if item.kind == "atomic_resp")
    snap = retry_resp.snapshot
    assert snap["io_atomic_resp_valid"] == 1
    assert snap["io_atomic_resp_bits_miss"] == 0
    assert snap["io_atomic_resp_bits_replay"] == 0
    assert snap["io_atomic_resp_bits_data"] == expected_window
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    for bank in range(32):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(expected_line, bank)
    assert [item.kind for item in first.responses] == ["atomic_resp"]
    assert [item.kind for item in retry.responses] == ["miss_req", "atomic_resp"]
    assert [item.kind for item in refill.responses] == ["s3_refill_resp"]
    await _drain(env, ["atomic_resp", "miss_req", "s3_refill_resp", "atomic_resp"])
    env.clear_control("replace_way")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {
        "accepted": 3,
        "completed": 3,
        "outstanding": 0,
        "responses": 4,
    }
    env.sample_coverage(
        "atomic",
        {
            "outcome": "amo_miss_refill",
            "amo_cmd": "add",
            "cas_width": None,
            "word_idx": 0,
            "mask_form": "full",
            "replay_cause": None,
            "write_enable": 1,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-006-AMO-REPLAY")
async def test_amo_swap_replay_miss_ready_low_then_retry(env):
    set_index, way, tag = 30, 3, 0x56
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    old_line = _line_from_bytes([(index * 13 + 0x31) & 0xFF for index in range(64)])
    amo_data = 0x0123456789ABCDEF
    amo_mask = 0xFF
    expected_line = (old_line & ~((1 << 64) - 1)) | (amo_data & ((1 << 64) - 1))
    expected_window = _atomic_window(old_line, 0)
    env.set_control("miss_req_ready", 0)
    await env.reset()

    first = await env.send_atomic(
        cmd=CMD_M_XCHG,
        vaddr=vaddr,
        addr=addr,
        word_idx=0,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=0,
    )
    assert first.accepted is True
    first_snaps = await _advance_to_completion(env, first)
    replay_resp = next(item for item in first.responses if item.kind == "atomic_resp")
    replay_snap = replay_resp.snapshot
    assert replay_snap["io_atomic_resp_valid"] == 1
    assert replay_snap["io_atomic_resp_bits_miss"] == 1
    assert replay_snap["io_atomic_resp_bits_replay"] == 1
    assert replay_snap["io_atomic_resp_bits_data"] == 0
    assert replay_snap["io_atomic_resp_bits_source"] == AMO_SOURCE
    env.sample_coverage(
        "atomic",
        {
            "outcome": "amo_replay",
            "amo_cmd": "swap",
            "cas_width": None,
            "word_idx": 0,
            "mask_form": "full",
            "replay_cause": "miss_ready_low",
            "write_enable": 0,
        },
    )
    for observed in first_snaps:
        assert not (
            observed.get("io_miss_req_valid", 0)
            and observed.get("io_miss_req_ready", 0)
        )
        assert observed.get("io_data_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
        assert observed.get("io_tag_write_valid", 0) == 0
    assert [item.kind for item in first.responses] == ["atomic_resp"]

    env.clear_control("miss_req_ready")
    retry = await env.send_atomic(
        cmd=CMD_M_XCHG,
        vaddr=vaddr,
        addr=addr,
        word_idx=0,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=0,
    )
    assert retry.accepted is True
    retry_snaps = await _advance_until_response(env, retry, "miss_req")
    retry_miss = next(item for item in retry.responses if item.kind == "miss_req")
    assert retry_miss.snapshot["io_miss_req_valid"] == 1
    assert retry_miss.snapshot["io_miss_req_bits_source"] == AMO_SOURCE
    assert retry_miss.snapshot["io_miss_req_bits_cmd"] == CMD_M_XCHG
    assert retry_miss.snapshot["io_miss_req_bits_amo_data"] == amo_data
    assert retry_miss.snapshot["io_miss_req_bits_amo_mask"] == amo_mask
    for observed in retry_snaps:
        assert observed.get("io_atomic_resp_valid", 0) == 0
    assert retry.completed is False

    env.set_control("replace_way", way)
    env.provide_refill_info(
        store_data=old_line,
        store_mask=MASK_ALL_ONES_64,
        miss_param=0,
        error_tl_denied=0,
        error_tl_corrupt=0,
        refill_latency=0x42,
    )
    refill = await env.send_refill(
        **_refill_fields(
            addr=addr,
            vaddr=vaddr,
            cmd=CMD_M_XCHG,
            source=AMO_SOURCE,
            miss_id=10,
            way=way,
            id=0,
            word_idx=0,
            amo_data=amo_data,
            amo_mask=amo_mask,
            amo_cmp=0,
        )
    )
    assert refill.accepted is True
    for _ in range(24):
        if retry.completed and refill.completed:
            break
        await env.cycle(1)
    assert retry.completed is True and refill.completed is True
    retry_resp = next(item for item in retry.responses if item.kind == "atomic_resp")
    snap = retry_resp.snapshot
    assert snap["io_atomic_resp_valid"] == 1
    assert snap["io_atomic_resp_bits_miss"] == 0
    assert snap["io_atomic_resp_bits_replay"] == 0
    assert snap["io_atomic_resp_bits_data"] == expected_window
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    for bank in range(32):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(
            expected_line, bank
        )
    assert snap["io_tag_write_valid"] == 1
    assert snap["io_tag_write_bits_idx"] == set_index
    assert snap["io_tag_write_bits_way_en"] == (1 << way)
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
    assert [item.kind for item in first.responses] == ["atomic_resp"]
    assert [item.kind for item in retry.responses] == ["miss_req", "atomic_resp"]
    assert [item.kind for item in refill.responses] == ["s3_refill_resp"]
    await _drain(env, ["atomic_resp", "miss_req", "s3_refill_resp", "atomic_resp"])
    env.clear_control("replace_way")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {
        "accepted": 3,
        "completed": 3,
        "outstanding": 0,
        "responses": 4,
    }
    env.sample_coverage(
        "atomic",
        {
            "outcome": "amo_miss_refill",
            "amo_cmd": "swap",
            "cas_width": None,
            "word_idx": 0,
            "mask_form": "full",
            "replay_cause": None,
            "write_enable": 1,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-014-AMOCAS-MATCH / S-FP-014-AMOCAS-MISMATCH
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-014-AMOCAS-MATCH")
@pytest.mark.parametrize(
    "width_name,word_idx",
    [("B", 0), ("H", 1), ("W", 2), ("D", 3), ("D", 7), ("Q", 4)],
    ids=["casb-w0", "cash-w1", "casw-w2", "casd-w3", "casd-w7", "casq-w4"],
)
async def test_amocas_match_writes_replacement(env, width_name, word_idx):
    set_index, way, tag = 24, 1, 0
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    old_line = _line_from_bytes([(0x40 + index * 5) & 0xFF for index in range(64)])
    cmd = CAS_CMD[width_name]
    width_bytes = CAS_BYTES[width_name]
    amo_mask = (1 << width_bytes) - 1
    if width_name == "Q":
        amo_data = 0x112233445566778899AABBCCDDEEFF00
    else:
        amo_data = 0x1122334455667788
    old_window = _atomic_window(old_line, word_idx)
    expanded = _expand_byte_mask16(amo_mask)
    amo_cmp = old_window & expanded
    expected_line, expected_wmask = _cas_merge_line(
        old_line, cmd, word_idx, amo_mask, amo_data
    )
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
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
    responses = []
    for _ in range(len(request.responses)):
        responses.append(await env.receive_response(timeout_cycles=1))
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
    _assert_no_writes(snapshots, data=True, meta=True, tag=True)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {
        "accepted": 1,
        "completed": 1,
        "outstanding": 0,
        "responses": 1,
    }
    env.sample_coverage(
        "atomic",
        {
            "outcome": "cas_match",
            "amo_cmd": None,
            "cas_width": width_name.lower(),
            "word_idx": word_idx,
            "mask_form": "full",
            "replay_cause": None,
            "write_enable": 1,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-014-AMOCAS-MISMATCH")
@pytest.mark.parametrize(
    "width_name,word_idx",
    [("B", 0), ("H", 1), ("W", 2), ("D", 3), ("Q", 4)],
    ids=["casb-w0", "cash-w1", "casw-w2", "casd-w3", "casq-w4"],
)
async def test_amocas_mismatch_skips_data_write(env, width_name, word_idx):
    set_index, way, tag = 25, 2, 0
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    old_line = _line_from_bytes([(0x90 + index * 3) & 0xFF for index in range(64)])
    cmd = CAS_CMD[width_name]
    width_bytes = CAS_BYTES[width_name]
    amo_mask = (1 << width_bytes) - 1
    if width_name == "Q":
        amo_data = 0x0F1E2D3C4B5A69788796A5B4C3D2E1F0
    else:
        amo_data = 0x0F1E2D3C4B5A6978
    old_window = _atomic_window(old_line, word_idx)
    expanded = _expand_byte_mask16(amo_mask)
    match_cmp = old_window & expanded
    amo_cmp = match_cmp ^ (1 << (8 * (width_bytes - 1)))
    assert (expanded & (amo_cmp ^ old_window)) != 0
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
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
    responses = []
    for _ in range(len(request.responses)):
        responses.append(await env.receive_response(timeout_cycles=1))
    assert [item.kind for item in responses] == ["atomic_resp"]
    snap = responses[0].snapshot
    assert snap["io_atomic_resp_valid"] == 1
    assert snap["io_atomic_resp_bits_miss"] == 0
    assert snap["io_atomic_resp_bits_replay"] == 0
    assert snap["io_atomic_resp_bits_data"] == old_window
    assert snap["io_data_write_valid"] == 0
    _assert_no_writes(snapshots, data=False, meta=True, tag=True)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {
        "accepted": 1,
        "completed": 1,
        "outstanding": 0,
        "responses": 1,
    }
    env.sample_coverage(
        "atomic",
        {
            "outcome": "cas_mismatch",
            "amo_cmd": None,
            "cas_width": width_name.lower(),
            "word_idx": word_idx,
            "mask_form": "full",
            "replay_cause": None,
            "write_enable": 0,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-007-WB-BACKPRESSURE
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-007-WB-BACKPRESSURE")
async def test_probe_wb_backpressure_holds_until_ready(env):
    set_index, way, tag, req_id = 26, 2, 0, 19
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    line_data = _line_from_bytes([(index * 13 + 5) & 0xFF for index in range(64)])
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=line_data)
    env.set_control("wb_ready", 0)
    await env.reset()

    request = await env.send_probe(
        **_probe_fields(
            addr=addr,
            vaddr=vaddr,
            probe_param=PROBE_TO_T,
            probe_need_data=0,
            id=req_id,
        )
    )
    assert request.accepted is True
    stalled_snapshots = []
    for _ in range(6):
        stalled_snapshots.append(await env.cycle(1))
    assert request.completed is False
    wb_seen = [snap for snap in stalled_snapshots if snap.get("io_wb_valid", 0) == 1]
    assert len(wb_seen) >= 2
    first_wb = wb_seen[0]
    for snap in wb_seen:
        assert snap["io_wb_ready"] == 0
        assert snap["io_wb_bits_param"] == first_wb["io_wb_bits_param"]
        assert snap["io_wb_bits_voluntary"] == first_wb["io_wb_bits_voluntary"]
        assert snap["io_wb_bits_hasData"] == first_wb["io_wb_bits_hasData"]
        assert snap["io_wb_bits_corrupt"] == first_wb["io_wb_bits_corrupt"]
        assert snap["io_wb_bits_addr"] == first_wb["io_wb_bits_addr"]
        assert snap["io_wb_bits_data"] == first_wb["io_wb_bits_data"]
        assert snap["io_probe_resp_valid"] == 0
        assert snap["io_meta_write_valid"] == 0
    assert first_wb["io_wb_bits_param"] == WB_PARAM_TTO_T
    assert first_wb["io_wb_bits_voluntary"] == 0
    assert first_wb["io_wb_bits_hasData"] == 1
    assert first_wb["io_wb_bits_corrupt"] == 0
    assert first_wb["io_wb_bits_addr"] == addr
    assert first_wb["io_wb_bits_data"] == line_data

    env.clear_control("wb_ready")
    release_snapshots = await _advance_to_completion(env, request)
    all_snaps = stalled_snapshots + release_snapshots
    # The held writeback is delivered together with its single probe_resp and
    # meta_write update; no second committed transfer may appear.
    commit_snaps = [
        snap
        for snap in all_snaps
        if snap.get("io_wb_valid")
        and snap.get("io_wb_ready")
        and snap.get("io_probe_resp_valid")
    ]
    assert len(commit_snaps) == 1
    handshake = commit_snaps[0]
    assert handshake["io_probe_resp_bits_replay"] == 0
    assert handshake["io_wb_bits_param"] == WB_PARAM_TTO_T
    assert handshake["io_wb_bits_voluntary"] == 0
    assert handshake["io_wb_bits_hasData"] == 1
    assert handshake["io_wb_bits_data"] == line_data
    assert handshake["io_wb_bits_addr"] == addr
    assert handshake["io_wb_bits_corrupt"] == 0
    assert handshake["io_meta_write_valid"] == 1
    assert handshake["io_meta_write_bits_idx"] == set_index
    assert handshake["io_meta_write_bits_way_en"] == (1 << way)
    assert handshake["io_meta_write_bits_meta_coh_state"] == COH_TRUNK
    assert handshake["io_tag_write_valid"] == 0
    assert handshake["io_data_write_valid"] == 0
    assert len(_find_snapshots(all_snaps, "io_meta_write_valid")) == 1
    assert len(_find_snapshots(all_snaps, "io_probe_resp_valid")) == 1
    responses = []
    for _ in range(len(request.responses)):
        responses.append(await env.receive_response(timeout_cycles=1))
    assert sorted(item.kind for item in responses) == ["probe_resp", "wb"]
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "probe",
        {
            "outcome": "hit_dirty",
            "old_coh": "dirty",
            "probe_param": "toT",
            "need_data": 0,
            "wb_param": "TtoT",
            "has_data": 1,
            "wb_backpressure": 1,
            "meta_write": 1,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-012-ADDR-WAY
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-012-ADDR-WAY")
@pytest.mark.parametrize(
    "kind,set_index,way,tag",
    [
        ("store", 0, 0, 0),
        ("store", 1, 3, 0),
        ("store", 63, 2, 0),
        ("amo", 240, 1, 0),
        ("amo", 255, 2, 0),
        ("refill", 200, 0, 0x12345),
        ("refill", 255, 3, 0x800000001),
        ("refill", 2, 1, 0x123),
        ("refill", 250, 2, 0x456),
    ],
    ids=[
        "store-set0-way0",
        "store-set1-way3",
        "store-set63-way2",
        "amo-set240-way1",
        "amo-set255-way2",
        "refill-set200-way0-tagmid",
        "refill-set255-way3-taghigh",
        "refill-set2-way1-taglow",
        "refill-set250-way2-tagmid",
    ],
)
async def test_addr_way_index_and_write_target(env, kind, set_index, way, tag):
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    expected_idx = _ora_addr_index(vaddr)
    assert expected_idx == set_index
    old_line = _line_from_bytes([(index * 17 + 0x33) & 0xFF for index in range(64)])
    await env.reset()

    if kind == "store":
        env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
        new_line = _line_from_bytes([(0xFF - index * 2) & 0xFF for index in range(64)])
        request = await env.send_store(
            addr=addr,
            vaddr=vaddr,
            data=new_line,
            mask=MASK_ALL_ONES_64,
            id=4,
        )
        accept_snap = env.last_snapshot
        assert request.accepted is True
        snapshots = [accept_snap] + await _advance_to_completion(env, request)
        _assert_index_read_observed(snapshots, expected_idx)
        responses = []
        for _ in range(len(request.responses)):
            responses.append(await env.receive_response(timeout_cycles=1))
        assert [item.kind for item in responses] == ["store_hit_resp"]
        assert responses[0].id == 4
        snap = responses[0].snapshot
        assert snap["io_data_write_valid"] == 1
        assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
        assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
        assert snap["io_data_write_dup_0_bits_addr"] == vaddr
        for bank in range(32):
            assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(new_line, bank)
        assert snap["io_tag_write_valid"] == 0
        assert snap["io_meta_write_valid"] == 0
        replace_snaps = _find_snapshots(snapshots, "io_replace_access_valid")
        assert replace_snaps
        for observed in replace_snaps:
            assert observed["io_replace_access_bits_set"] == expected_idx
            assert observed["io_replace_access_bits_way"] == way
    elif kind == "amo":
        env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
        old_word = old_line & ((1 << 64) - 1)
        expected_word = (old_word + 0x21) & ((1 << 64) - 1)
        request = await env.send_atomic(
            cmd=CMD_M_XADD,
            vaddr=vaddr,
            addr=addr,
            word_idx=0,
            amo_data=0x21,
            amo_mask=0xFF,
            amo_cmp=0,
        )
        accept_snap = env.last_snapshot
        assert request.accepted is True
        snapshots = [accept_snap] + await _advance_to_completion(env, request)
        _assert_index_read_observed(snapshots, expected_idx)
        responses = []
        for _ in range(len(request.responses)):
            responses.append(await env.receive_response(timeout_cycles=1))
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
        line_data = _line_from_bytes([(index * 19 + 0x55) & 0xFF for index in range(64)])
        env.set_control("replace_way", way)
        env.provide_refill_info(
            store_data=line_data,
            store_mask=MASK_ALL_ONES_64,
            miss_param=0,
            error_tl_denied=0,
            error_tl_corrupt=0,
            refill_latency=0x52,
        )
        request = await env.send_refill(
            **_refill_fields(
                addr=addr,
                vaddr=vaddr,
                cmd=CMD_M_XRD,
                source=LOAD_SOURCE,
                miss_id=9,
                way=way,
                id=3,
                pf_source=5,
                access=1,
            )
        )
        accept_snap = env.last_snapshot
        assert request.accepted is True
        snapshots = [accept_snap] + await _advance_to_completion(env, request)
        _assert_index_read_observed(snapshots, expected_idx)
        responses = []
        for _ in range(len(request.responses)):
            responses.append(await env.receive_response(timeout_cycles=1))
        assert [item.kind for item in responses] == ["s3_refill_resp"]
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
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    if kind == "refill":
        env.sample_coverage(
            "address",
            {
                "request_kind": "refill",
                "set_index": set_index,
                "hit_way": None,
                "replace_way": way,
                "way_en": 1 << way,
            },
        )
    else:
        env.sample_coverage(
            "address",
            {
                "request_kind": "store_hit" if kind == "store" else "amo_hit",
                "set_index": set_index,
                "hit_way": way,
                "replace_way": None,
                "way_en": 1 << way,
            },
        )


# ---------------------------------------------------------------------------
# S-FP-015-BTOT-GROW / S-FP-015-BTOT-SATURATE
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-015-BTOT-GROW")
@pytest.mark.parametrize(
    "btot_mask,way",
    [
        (0b0000, 0),
        (0b0001, 1),
        (0b0011, 2),
        (0b0101, 1),
        (0b0110, 0),
    ],
    ids=[
        "btot0-way0",
        "btot1-way1",
        "btot2-way2",
        "btot2-free-way1",
        "btot2-free-way0",
    ],
)
async def test_btot_grow_miss_and_refill(env, btot_mask, way):
    set_index, tag, req_id = 27, 0, 31
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    old_line = _line_from_bytes([(index * 11 + 0x60) & 0xFF for index in range(64)])
    new_line = _line_from_bytes([(index * 23 + 0x07) & 0xFF for index in range(64)])
    assert bin(btot_mask).count("1") < 3
    free_mask = (~btot_mask) & 0xF
    expected_next = free_mask & -free_mask
    assert expected_next != 0
    expected_way = expected_next.bit_length() - 1
    # The resident Branch line is the lowest free (non-BtoT) way for these
    # distributions, so the BtoT refill targets the selected next_evict_way.
    assert expected_next == (1 << way)
    assert expected_way == way
    env.preload_line(set_index, way, tag=tag, coh=COH_BRANCH, data=old_line)
    env.set_control("btot_ways_for_set", btot_mask)
    await env.reset()

    request = await env.send_store(
        addr=addr,
        vaddr=vaddr,
        data=new_line,
        mask=MASK_ALL_ONES_64,
        id=req_id,
    )
    assert request.accepted is True
    grow_snaps = await _advance_until_response(env, request, "miss_req")
    miss_resp = next(item for item in request.responses if item.kind == "miss_req")
    miss_snap = miss_resp.snapshot
    assert miss_snap["io_miss_req_valid"] == 1
    assert miss_snap["io_miss_req_ready"] == 1
    assert miss_snap["io_miss_req_bits_source"] == STORE_SOURCE
    assert miss_snap["io_miss_req_bits_cmd"] == CMD_M_XWR
    assert miss_snap["io_miss_req_bits_addr"] == addr
    assert miss_snap["io_miss_req_bits_vaddr"] == vaddr
    assert miss_snap["io_miss_req_bits_id"] == req_id
    assert miss_snap["io_miss_req_bits_isBtoT"] == 1
    assert miss_snap["io_miss_req_bits_cancel"] == 0
    assert miss_snap["io_miss_req_bits_occupy_way"] == (1 << way)
    assert miss_snap["io_miss_req_bits_store_data"] == new_line
    assert miss_snap["io_miss_req_bits_store_mask"] == MASK_ALL_ONES_64
    assert miss_snap["io_miss_req_bits_full_overwrite"] == 1
    assert miss_snap["io_mainpipe_info_s2_next_evict_way"] == expected_next
    assert miss_snap["io_mainpipe_info_s2_evict_BtoT_way"] == 0
    for observed in grow_snaps:
        assert observed.get("io_data_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
        assert observed.get("io_tag_write_valid", 0) == 0

    rest_snaps = await _advance_to_completion(env, request)
    hit_resp = next(item for item in request.responses if item.kind == "store_hit_resp")
    assert hit_resp.id == req_id
    assert hit_resp.snapshot["io_store_hit_resp_valid"] == 1
    _assert_no_writes(grow_snaps + rest_snaps)

    env.set_control("replace_way", expected_way)
    env.provide_refill_info(
        store_data=new_line,
        store_mask=MASK_ALL_ONES_64,
        miss_param=0,
        error_tl_denied=0,
        error_tl_corrupt=0,
        refill_latency=0x61,
    )
    refill = await env.send_refill(
        **_refill_fields(
            addr=addr,
            vaddr=vaddr,
            cmd=CMD_M_XWR,
            source=STORE_SOURCE,
            miss_id=8,
            way=expected_way,
            id=req_id,
            miss_fail_cause_evict_btot=1,
        )
    )
    assert refill.accepted is True
    refill_snaps = await _advance_to_completion(env, refill)
    refill_resp = next(item for item in refill.responses if item.kind == "s3_refill_resp")
    rsnap = refill_resp.snapshot
    assert rsnap["io_tag_write_valid"] == 1
    assert rsnap["io_tag_write_bits_idx"] == set_index
    assert rsnap["io_tag_write_bits_way_en"] == expected_next
    assert rsnap["io_meta_write_valid"] == 1
    assert rsnap["io_meta_write_bits_idx"] == set_index
    assert rsnap["io_meta_write_bits_way_en"] == expected_next
    assert rsnap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
    assert rsnap["io_data_write_valid"] == 1
    assert rsnap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    assert rsnap["io_data_write_dup_0_bits_way_en"] == expected_next
    for bank in range(32):
        assert rsnap[f"io_data_write_bits_data_{bank}"] == _bank_of(new_line, bank)
    assert [item.kind for item in request.responses] == ["miss_req", "store_hit_resp"]
    assert [item.kind for item in refill.responses] == ["s3_refill_resp"]
    env.clear_control("replace_way")
    env.clear_control("btot_ways_for_set")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 2 and status["completed"] == 2
    assert status["outstanding"] == 0
    env.sample_coverage(
        "growth",
        {
            "outcome": "grow",
            "btot_count": bin(btot_mask).count("1"),
            "next_evict_way": expected_next,
            "cancel": 0,
        },
    )
    env.sample_coverage(
        "store",
        {
            "outcome": "miss",
            "mask_form": "full_line",
            "hit_coh": None,
            "miss_reason": "coh_no_permission",
            "full_overwrite": 1,
            "replay_cause": None,
            "readline": None,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-015-BTOT-SATURATE")
@pytest.mark.parametrize(
    "btot_mask",
    [0b0111, 0b1111],
    ids=["btot3", "btot4"],
)
async def test_btot_saturate_cancel_and_replay(env, btot_mask):
    set_index, way, tag, req_id = 28, 0, 0, 37
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    old_line = _line_from_bytes([(index * 29 + 0x13) & 0xFF for index in range(64)])
    new_line = _line_from_bytes([(index * 31 + 0x09) & 0xFF for index in range(64)])
    assert bin(btot_mask).count("1") >= 3
    free_mask = (~btot_mask) & 0xF
    expected_next = free_mask & -free_mask
    env.preload_line(set_index, way, tag=tag, coh=COH_BRANCH, data=old_line)
    env.set_control("btot_ways_for_set", btot_mask)
    await env.reset()

    request = await env.send_store(
        addr=addr,
        vaddr=vaddr,
        data=new_line,
        mask=MASK_ALL_ONES_64,
        id=req_id,
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = []
    for _ in range(len(request.responses)):
        responses.append(await env.receive_response(timeout_cycles=1))
    kinds = [item.kind for item in responses]
    assert "store_replay_resp" in kinds
    assert "store_hit_resp" not in kinds
    replay = next(item for item in responses if item.kind == "store_replay_resp")
    assert replay.id == req_id
    assert replay.snapshot["io_store_replay_resp_valid"] == 1
    miss_snaps = _find_snapshots(snapshots, "io_miss_req_valid")
    assert miss_snaps
    cancel_snaps = [
        snap for snap in miss_snaps if snap.get("io_miss_req_bits_cancel", 0) == 1
    ]
    assert cancel_snaps
    cancel_snap = cancel_snaps[0]
    assert cancel_snap["io_miss_req_bits_isBtoT"] == 1
    assert cancel_snap["io_mainpipe_info_s2_next_evict_way"] == expected_next
    assert cancel_snap["io_miss_req_bits_occupy_way"] == (1 << way)
    assert cancel_snap["io_miss_req_bits_id"] == req_id
    assert cancel_snap["io_miss_req_bits_source"] == STORE_SOURCE
    assert cancel_snap["io_miss_req_bits_cmd"] == CMD_M_XWR
    assert cancel_snap["io_miss_req_bits_store_data"] == new_line
    assert cancel_snap["io_miss_req_bits_store_mask"] == MASK_ALL_ONES_64
    for observed in snapshots:
        assert observed.get("io_store_hit_resp_valid", 0) == 0
        assert observed.get("io_data_write_valid", 0) == 0
        assert observed.get("io_meta_write_valid", 0) == 0
        assert observed.get("io_tag_write_valid", 0) == 0
    env.clear_control("btot_ways_for_set")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "growth",
        {
            "outcome": "saturate",
            "btot_count": bin(btot_mask).count("1"),
            "next_evict_way": expected_next,
            "cancel": 1,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-018-SET-CONFLICT
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-018-SET-CONFLICT")
async def test_set_conflict_skid_holds_and_orders_two_stores(env):
    set_index, way, tag = 29, 1, 0
    vaddr = _vaddr_for_index(set_index)
    addr = _addr_for_index(set_index, tag)
    old_line = _line_from_bytes([(index * 37 + 0x05) & 0xFF for index in range(64)])
    line1 = _line_from_bytes([(0x11 + index) & 0xFF for index in range(64)])
    line2 = _line_from_bytes([(0xE0 - index) & 0xFF for index in range(64)])
    # Trunk->Dirty on the first hit gives the second same-set store a visible
    # ordered meta side effect in addition to the two ordered data writes.
    env.preload_line(set_index, way, tag=tag, coh=COH_TRUNK, data=old_line)
    await env.reset()

    first = await env.send_store(
        addr=addr, vaddr=vaddr, data=line1, mask=MASK_ALL_ONES_64, id=11
    )
    assert first.accepted is True
    second = env.offer_store(
        addr=addr, vaddr=vaddr, data=line2, mask=MASK_ALL_ONES_64, id=12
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

    # The one-entry skid buffer backpressures the store channel while it holds
    # the second same-set request behind the first in-flight transaction.
    stalled_ready = [
        snap for snap in snapshots if snap.get("io_store_req_ready", 0) == 0
    ]
    assert stalled_ready, "store_req_ready never dropped while skid was occupied"

    responses = []
    for _ in range(len(first.responses) + len(second.responses)):
        responses.append(await env.receive_response(timeout_cycles=1))
    assert [item.kind for item in responses] == [
        "store_hit_resp",
        "store_hit_resp",
    ]
    assert [item.id for item in responses] == [11, 12]
    assert responses[0].cycle < responses[1].cycle

    write_snaps = [snap for snap in snapshots if snap.get("io_data_write_valid", 0) == 1]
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
            assert write_snap["io_meta_write_valid"] == 1
            assert write_snap["io_meta_write_bits_idx"] == set_index
            assert write_snap["io_meta_write_bits_way_en"] == (1 << way)
            assert write_snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
        else:
            assert write_snap["io_meta_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {
        "accepted": 2,
        "completed": 2,
        "outstanding": 0,
        "responses": 2,
    }
    env.sample_coverage(
        "pipeline", {"conflict": 1, "order": "in_order"}
    )
