"""Real-DUT basic transaction API functional tests (stage 12).

Each case drives one minimal legal transaction through the environment
transaction API (``env.send_*``, ``env.cycle``, ``env.receive_response``,
``env.finish``), never through raw pins or Execution.Step, and compares the
observed same-cycle full-channel snapshots against independent models.  The
numeric producer encodings used for stimulus (coh state 0..3 = Nothing / Branch
/ Trunk / Dirty, probe_param 0..2 = toT / toB / toN, WB param table, store
source/cmd, prefetch source/cmd, AMO command codes) are candidate inferred
encodings recorded in docs/spec/verification/MainPipe.md section 10 and remain
open until an independent producer contract is provided.

Independent oracles implemented here (none reads DUT outputs to build expected):
* ORA-LINE64 / ORA-MASK-INV: 64-bit byte mask (2 bits per 16-bit bank) is
  converted to bank write/full-write masks and the merged 64B line is computed
  byte-by-byte from the preloaded old line and request data.
* ORA-ALU: 8-byte old word and amo_data/amo_mask are evaluated by an independent
  word model (ADD, SWAP) and merged over the 16-byte pre-operation window.
* ORA-COH: old coh x probe_param is looked up in an independent transition
  table yielding new coh, WB param, and hasData condition.
* ORA-REFILL: refill_req and refill_info independently derive tag, idx,
  one-hot way_en, full-line data, new coh, flag writes and s3_refill_resp.
"""

import pytest

# Independent semantic tables (candidate inferred numeric encodings).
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

CMD_M_XWR = 1
CMD_M_PFR = 2
CMD_M_XRD = 0
CMD_M_XADD = 8
CMD_M_XCHG = 1

MASK_ALL_ONES_64 = (1 << 64) - 1


def _vaddr_for(set_index):
    """Virtual block address with zero high page bits and idx=vaddr[11:6]."""
    assert 0 <= set_index < 64
    return set_index << 6


def _addr_for(set_index, tag):
    """Physical block address sharing the vaddr page offset with a tag.

    Hit-path preconditions use tag=0: the environment drives only the 36-bit
    tag into the 43-bit tag_resp port without an ECC codeword, so only the
    default all-zero tag is a legal no-ECC-error precondition (spec 10.4).
    Nonzero tags are only used for refill installs whose tag_read is a miss.
    """
    return ((tag & ((1 << 36) - 1)) << 12) | _vaddr_for(set_index)


def _line_from_bytes(values):
    data = 0
    for index, value in enumerate(values):
        data |= (value & 0xFF) << (8 * index)
    return data


def _bank_of(line_data, bank):
    return (line_data >> (16 * bank)) & 0xFFFF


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


def _store_mask_form(byte_mask):
    """Classify a legal 64-bit byte mask into the C-FP-002 mask forms."""
    if byte_mask == MASK_ALL_ONES_64:
        return "full_line"
    if byte_mask == 0xFF:
        return "low_8b"
    for offset in range(1, 8):
        if byte_mask == (0xFF << (8 * offset)):
            return "aligned_word"
    if byte_mask & (byte_mask - 1) == 0:
        return "single_byte"
    return "partial_bank"


_WB_PARAM_NAMES = {
    WB_PARAM_TTO_T: "TtoT",
    WB_PARAM_TTO_B: "TtoB",
    WB_PARAM_TTO_N: "TtoN",
    WB_PARAM_BTO_B: "BtoB",
    WB_PARAM_BTO_N: "BtoN",
    WB_PARAM_NTO_N: "NtoN",
}


# Independent ORA-COH transition table: (old_coh, probe_param) -> (new_coh, wb_param)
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
    pf_source=0,
    access=0,
):
    return {
        "miss_id": miss_id,
        "occupy_way": 1 << way,
        "miss_fail_cause_evict_btot": 0,
        "source": source,
        "cmd": cmd,
        "vaddr": vaddr,
        "addr": addr,
        "word_idx": 0,
        "amo_data": 0,
        "amo_mask": 0,
        "amo_cmp": 0,
        "pf_source": pf_source,
        "access": access,
        "id": id,
    }


async def _advance_to_completion(env, request, max_cycles=16):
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


async def _consume_responses(env, request):
    responses = []
    for _ in range(len(request.responses)):
        responses.append(await env.receive_response(timeout_cycles=1))
    return responses


def _find_snapshots(snapshots, key):
    return [snap for snap in snapshots if snap.get(key, 0)]


async def _start(env):
    await env.reset()


# ---------------------------------------------------------------------------
# S-FP-001-STORE-HIT
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-001-STORE-HIT")
async def test_store_hit_full_line_trunk_to_dirty(env):
    set_index, way, tag, req_id = 3, 2, 0, 5
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    old_line = _line_from_bytes([(index * 7 + 1) & 0xFF for index in range(64)])
    new_line = _line_from_bytes([(0xFF - index * 3) & 0xFF for index in range(64)])
    env.preload_line(set_index, way, tag=tag, coh=COH_TRUNK, data=old_line)
    await _start(env)

    request = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=MASK_ALL_ONES_64, id=req_id
    )
    accept_snap = env.last_snapshot
    assert request.accepted is True
    assert accept_snap["io_store_req_valid"] == 1
    assert accept_snap["io_store_req_ready"] == 1
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["store_hit_resp"]
    response = responses[0]
    assert response.id == req_id
    assert _find_snapshots(snapshots, "io_data_readline_valid") == []
    snap = response.snapshot
    assert snap["io_store_hit_resp_valid"] == 1
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    for bank in range(32):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(new_line, bank)
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_idx"] == set_index
    assert snap["io_meta_write_bits_way_en"] == (1 << way)
    assert snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_miss_req_valid"] == 0
    assert snap["io_store_replay_resp_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status == {"accepted": 1, "completed": 1, "outstanding": 0, "responses": 1}
    env.sample_coverage(
        "store",
        {
            "outcome": "hit",
            "mask_form": "full_line",
            "hit_coh": "trunk",
            "miss_reason": None,
            "full_overwrite": None,
            "replay_cause": None,
            "readline": "not_issued",
        },
    )
    env.sample_coverage("pipeline", {"conflict": 0, "order": "in_order"})


@pytest.mark.api
@pytest.mark.scenario("S-FP-001-STORE-HIT")
async def test_store_hit_full_line_dirty_no_meta_write(env):
    set_index, way, tag, req_id = 4, 1, 0, 6
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    old_line = _line_from_bytes([(index * 5 + 3) & 0xFF for index in range(64)])
    new_line = _line_from_bytes([(index * 11) & 0xFF for index in range(64)])
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
    await _start(env)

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
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xFFFFFFFF
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    for bank in range(32):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(new_line, bank)
    assert snap["io_meta_write_valid"] == 0
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_miss_req_valid"] == 0
    assert snap["io_store_replay_resp_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "store",
        {
            "outcome": "hit",
            "mask_form": "full_line",
            "hit_coh": "dirty",
            "miss_reason": None,
            "full_overwrite": None,
            "replay_cause": None,
            "readline": "not_issued",
        },
    )


# ---------------------------------------------------------------------------
# S-FP-002-STORE-MASK
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-002-STORE-MASK")
async def test_store_hit_partial_byte_mask(env):
    set_index, way, tag, req_id = 5, 1, 0, 7
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    old_line = _line_from_bytes([(0xA0 + index) & 0xFF for index in range(64)])
    new_line = _line_from_bytes([(0x30 + index) & 0xFF for index in range(64)])
    # Byte 10 (bank 5 low byte) only: partial bank -> readline + byte merge.
    byte_mask = 1 << 10
    expected_line = _merge_store_line(old_line, new_line, byte_mask)
    expected_wmask, expected_rmask = _mask_banks(byte_mask)
    assert expected_wmask == (1 << 5) and expected_rmask == (1 << 5)
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
    await _start(env)

    request = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=byte_mask, id=req_id
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["store_hit_resp"]
    assert responses[0].id == req_id

    readlines = _find_snapshots(snapshots, "io_data_readline_valid")
    assert len(readlines) == 1
    rl = readlines[0]
    assert rl["io_data_readline_bits_rmask"] == expected_rmask
    assert rl["io_data_readline_bits_way"] == way
    assert rl["io_data_readline_bits_addr"] & 0x3F == 0

    snap = responses[0].snapshot
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == expected_wmask
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    assert snap["io_data_write_bits_data_5"] == _bank_of(expected_line, 5)
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_meta_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "store",
        {
            "outcome": "hit",
            "mask_form": "single_byte",
            "hit_coh": "dirty",
            "miss_reason": None,
            "full_overwrite": None,
            "replay_cause": None,
            "readline": "issued",
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-002-STORE-MASK")
async def test_store_hit_full_bank_mask_skips_readline(env):
    set_index, way, tag, req_id = 6, 3, 0, 8
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    old_line = _line_from_bytes([(index * 3 + 0x40) & 0xFF for index in range(64)])
    new_line = _line_from_bytes([(0xF0 - index) & 0xFF for index in range(64)])
    # Both bytes of bank 2 (bits 4 and 5): full-bank write, no readline.
    byte_mask = 0x30
    expected_line = _merge_store_line(old_line, new_line, byte_mask)
    expected_wmask, expected_rmask = _mask_banks(byte_mask)
    assert expected_wmask == (1 << 2) and expected_rmask == 0
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
    await _start(env)

    request = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=byte_mask, id=req_id
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["store_hit_resp"]
    assert responses[0].id == req_id
    assert _find_snapshots(snapshots, "io_data_readline_valid") == []
    snap = responses[0].snapshot
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == expected_wmask
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    assert snap["io_data_write_bits_data_2"] == _bank_of(expected_line, 2)
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_meta_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-FP-002-STORE-MASK")
@pytest.mark.parametrize(
    "byte_mask,expected_form",
    [
        (0xFF << 16, "aligned_word"),
        (0xFF, "low_8b"),
        ((1 << 1) | (1 << 4), "partial_bank"),
    ],
    ids=["aligned-word", "low-8b", "partial-bank"],
)
async def test_store_hit_mask_forms(env, byte_mask, expected_form):
    assert _store_mask_form(byte_mask) == expected_form
    set_index, way, tag, req_id = 20, 1, 0, 23
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    old_line = _line_from_bytes([(0x70 + index * 3) & 0xFF for index in range(64)])
    new_line = _line_from_bytes([(0x10 + index * 5) & 0xFF for index in range(64)])
    expected_line = _merge_store_line(old_line, new_line, byte_mask)
    expected_wmask, expected_rmask = _mask_banks(byte_mask)
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
    await _start(env)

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
    assert snap["io_meta_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "store",
        {
            "outcome": "hit",
            "mask_form": expected_form,
            "hit_coh": "dirty",
            "miss_reason": None,
            "full_overwrite": None,
            "replay_cause": None,
            "readline": "issued" if expected_rmask else "not_issued",
        },
    )


# ---------------------------------------------------------------------------
# S-FP-003-STORE-MISS
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-003-STORE-MISS")
@pytest.mark.parametrize(
    "byte_mask,expected_full_overwrite",
    [(MASK_ALL_ONES_64, 1), (0x1, 0)],
    ids=["full-line", "partial"],
)
async def test_store_miss_request_fields_and_response(
    env, byte_mask, expected_full_overwrite
):
    set_index, tag, req_id = 7, 0x333, 17
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    new_line = _line_from_bytes([(index * 13 + 5) & 0xFF for index in range(64)])
    await _start(env)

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

    miss_snapshots = _find_snapshots(snapshots, "io_miss_req_valid")
    handshakes = [
        snap
        for snap in miss_snapshots
        if snap.get("io_miss_req_ready", 0) and snap.get("io_miss_req_valid", 0)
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
    # Store miss produces no array write side effects.
    for snap in snapshots:
        assert snap.get("io_data_write_valid", 0) == 0
        assert snap.get("io_meta_write_valid", 0) == 0
        assert snap.get("io_tag_write_valid", 0) == 0
    assert hit_resp.snapshot["io_store_hit_resp_valid"] == 1
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "store",
        {
            "outcome": "miss",
            "mask_form": _store_mask_form(byte_mask),
            "hit_coh": None,
            "miss_reason": "tag_miss",
            "full_overwrite": expected_full_overwrite,
            "replay_cause": None,
            "readline": None,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-004-STORE-REPLAY
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-004-STORE-REPLAY")
async def test_store_miss_replay_then_retry(env):
    set_index, tag, req_id = 8, 0x444, 21
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    new_line = _line_from_bytes([(index * 17 + 1) & 0xFF for index in range(64)])
    env.set_control("miss_req_ready", 0)
    await _start(env)

    first = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=MASK_ALL_ONES_64, id=req_id
    )
    assert first.accepted is True
    snapshots = await _advance_to_completion(env, first)
    first_responses = await _consume_responses(env, first)
    assert [item.kind for item in first_responses] == ["store_replay_resp"]
    assert first_responses[0].id == req_id
    for snap in snapshots:
        assert snap.get("io_store_hit_resp_valid", 0) == 0
        assert not (
            snap.get("io_miss_req_valid", 0) and snap.get("io_miss_req_ready", 0)
        )
        assert snap.get("io_data_write_valid", 0) == 0
        assert snap.get("io_meta_write_valid", 0) == 0
        assert snap.get("io_tag_write_valid", 0) == 0
    env.sample_coverage(
        "store",
        {
            "outcome": "replay",
            "mask_form": "full_line",
            "hit_coh": None,
            "miss_reason": None,
            "full_overwrite": None,
            "replay_cause": "miss_ready_low",
            "readline": None,
        },
    )

    env.clear_control("miss_req_ready")
    retry = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=MASK_ALL_ONES_64, id=req_id
    )
    assert retry.accepted is True
    retry_snapshots = await _advance_to_completion(env, retry)
    retry_responses = await _consume_responses(env, retry)
    assert [item.kind for item in retry_responses] == ["miss_req", "store_hit_resp"]
    assert retry_responses[1].id == req_id
    handshakes = [
        snap
        for snap in _find_snapshots(retry_snapshots, "io_miss_req_valid")
        if snap.get("io_miss_req_ready", 0)
    ]
    assert len(handshakes) == 1
    assert handshakes[0]["io_miss_req_bits_id"] == req_id
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 2 and status["completed"] == 2
    assert status["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-FP-004-STORE-REPLAY")
async def test_store_miss_wbq_block_replay_then_retry(env):
    set_index, tag, req_id = 21, 0x555, 22
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    byte_mask = 1 << 1  # single byte: partial-bank merge on the retry
    new_line = _line_from_bytes([(index * 19 + 3) & 0xFF for index in range(64)])
    env.set_control("wbq_block_miss_req", 1)
    await _start(env)

    first = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=byte_mask, id=req_id
    )
    assert first.accepted is True
    snapshots = await _advance_to_completion(env, first)
    replay = next(
        item for item in first.responses if item.kind == "store_replay_resp"
    )
    assert replay.id == req_id
    assert replay.snapshot["io_store_replay_resp_valid"] == 1
    assert not any(item.kind == "store_hit_resp" for item in first.responses)
    # The replay outcome itself is observed and compared; sample before the
    # forbidden-side-effect checks so a DUT side-effect bug does not hide the
    # reached replay cause.
    env.sample_coverage(
        "store",
        {
            "outcome": "replay",
            "mask_form": _store_mask_form(byte_mask),
            "hit_coh": None,
            "miss_reason": None,
            "full_overwrite": None,
            "replay_cause": "wbq_block",
            "readline": None,
        },
    )
    for snap in snapshots:
        assert snap.get("io_store_hit_resp_valid", 0) == 0
        assert not (
            snap.get("io_miss_req_valid", 0) and snap.get("io_miss_req_ready", 0)
        )
        assert snap.get("io_data_write_valid", 0) == 0
        assert snap.get("io_meta_write_valid", 0) == 0
        assert snap.get("io_tag_write_valid", 0) == 0
    assert [item.kind for item in first.responses] == ["store_replay_resp"]
    await _consume_responses(env, first)

    env.clear_control("wbq_block_miss_req")
    retry = await env.send_store(
        addr=addr, vaddr=vaddr, data=new_line, mask=byte_mask, id=req_id
    )
    assert retry.accepted is True
    retry_snapshots = await _advance_to_completion(env, retry)
    retry_responses = await _consume_responses(env, retry)
    assert [item.kind for item in retry_responses] == ["miss_req", "store_hit_resp"]
    assert retry_responses[1].id == req_id
    handshakes = [
        snap
        for snap in _find_snapshots(retry_snapshots, "io_miss_req_valid")
        if snap.get("io_miss_req_ready", 0)
    ]
    assert len(handshakes) == 1
    assert handshakes[0]["io_miss_req_bits_id"] == req_id
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 2 and status["completed"] == 2
    assert status["outstanding"] == 0


# ---------------------------------------------------------------------------
# S-FP-005-AMO-HIT
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-005-AMO-HIT")
async def test_atomic_add_hit_returns_old_window_and_writes_sum(env):
    set_index, way, tag = 9, 0, 0
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    old_line = _line_from_bytes([(index + 0x10) & 0xFF for index in range(64)])
    old_word = old_line & ((1 << 64) - 1)
    amo_data = 0x123
    expected_word = (old_word + amo_data) & ((1 << 64) - 1)
    expected_window = old_line & ((1 << 128) - 1)
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
    await _start(env)

    request = await env.send_atomic(
        cmd=CMD_M_XADD,
        vaddr=vaddr,
        addr=addr,
        word_idx=0,
        amo_data=amo_data,
        amo_mask=0xFF,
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
    assert snap["io_data_write_bits_wmask"] == 0xF
    assert snap["io_data_write_dup_0_bits_way_en"] == (1 << way)
    for bank in range(4):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(expected_word, bank)
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_meta_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "atomic",
        {
            "outcome": "amo_hit",
            "amo_cmd": "add",
            "cas_width": None,
            "word_idx": 0,
            "mask_form": "full",
            "replay_cause": None,
            "write_enable": 1,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-005-AMO-HIT")
async def test_atomic_swap_partial_mask_preserves_unmasked_bytes(env):
    set_index, way, tag = 10, 2, 0
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    old_line = _line_from_bytes([(0x80 + index) & 0xFF for index in range(64)])
    old_word = old_line & ((1 << 64) - 1)
    amo_mask = 0x0F
    amo_data = 0x1122334489ABCDEF
    expected_word = (old_word & ~0xFFFFFFFF) | (amo_data & 0xFFFFFFFF)
    expected_window = old_line & ((1 << 128) - 1)
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=old_line)
    await _start(env)

    request = await env.send_atomic(
        cmd=CMD_M_XCHG,
        vaddr=vaddr,
        addr=addr,
        word_idx=0,
        amo_data=amo_data,
        amo_mask=amo_mask,
        amo_cmp=0,
    )
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    assert [item.kind for item in responses] == ["atomic_resp"]
    snap = responses[0].snapshot
    assert snap["io_atomic_resp_bits_miss"] == 0
    assert snap["io_atomic_resp_bits_replay"] == 0
    assert snap["io_atomic_resp_bits_data"] == expected_window
    assert snap["io_data_write_valid"] == 1
    assert snap["io_data_write_bits_wmask"] == 0xF
    for bank in range(4):
        assert snap[f"io_data_write_bits_data_{bank}"] == _bank_of(expected_word, bank)
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_meta_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "atomic",
        {
            "outcome": "amo_hit",
            "amo_cmd": "swap",
            "cas_width": None,
            "word_idx": 0,
            "mask_form": "partial",
            "replay_cause": None,
            "write_enable": 1,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-007-PROBE-DIRTY / S-FP-007-PROBE-CLEAN-DATA / S-FP-008-PROBE-MISS
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-007-PROBE-DIRTY")
async def test_probe_dirty_to_trunk(env):
    set_index, way, tag, req_id = 11, 2, 0, 13
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    line_data = _line_from_bytes([(index * 19 + 7) & 0xFF for index in range(64)])
    env.preload_line(set_index, way, tag=tag, coh=COH_DIRTY, data=line_data)
    await _start(env)

    fields = _probe_fields(
        addr=addr, vaddr=vaddr, probe_param=PROBE_TO_T, probe_need_data=0, id=req_id
    )
    request = await env.send_probe(**fields)
    assert request.accepted is True
    snapshots = await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    by_kind = {item.kind: item for item in responses}
    assert sorted(by_kind) == ["probe_resp", "wb"]
    wb, probe_resp = by_kind["wb"], by_kind["probe_resp"]
    assert wb.cycle == probe_resp.cycle
    snap = wb.snapshot
    assert snap["io_wb_valid"] == 1 and snap["io_wb_ready"] == 1
    assert snap["io_wb_bits_param"] == WB_PARAM_TTO_T
    assert snap["io_wb_bits_voluntary"] == 0
    assert snap["io_wb_bits_hasData"] == 1
    assert snap["io_wb_bits_data"] == line_data
    assert snap["io_wb_bits_addr"] == addr
    assert snap["io_wb_bits_corrupt"] == 0
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_idx"] == set_index
    assert snap["io_meta_write_bits_way_en"] == (1 << way)
    assert snap["io_meta_write_bits_meta_coh_state"] == COH_TRUNK
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_data_write_valid"] == 0
    assert probe_resp.snapshot["io_probe_resp_valid"] == 1
    assert probe_resp.snapshot["io_probe_resp_bits_replay"] == 0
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
            "wb_backpressure": 0,
            "meta_write": 1,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-007-PROBE-CLEAN-DATA")
@pytest.mark.parametrize(
    "probe_need_data,expected_has_data",
    [(0, 0), (1, 1)],
    ids=["no-data", "need-data"],
)
async def test_probe_clean_to_branch_has_data_condition(
    env, probe_need_data, expected_has_data
):
    set_index, way, tag, req_id = 12, 1, 0, 14
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    line_data = _line_from_bytes([(index * 23 + 9) & 0xFF for index in range(64)])
    env.preload_line(set_index, way, tag=tag, coh=COH_TRUNK, data=line_data)
    await _start(env)

    fields = _probe_fields(
        addr=addr,
        vaddr=vaddr,
        probe_param=PROBE_TO_B,
        probe_need_data=probe_need_data,
        id=req_id,
    )
    request = await env.send_probe(**fields)
    assert request.accepted is True
    await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    by_kind = {item.kind: item for item in responses}
    assert sorted(by_kind) == ["probe_resp", "wb"]
    snap = by_kind["wb"].snapshot
    assert snap["io_wb_bits_param"] == WB_PARAM_TTO_B
    assert snap["io_wb_bits_voluntary"] == 0
    assert snap["io_wb_bits_hasData"] == expected_has_data
    if expected_has_data:
        assert snap["io_wb_bits_data"] == line_data
    assert snap["io_wb_bits_addr"] == addr
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_idx"] == set_index
    assert snap["io_meta_write_bits_way_en"] == (1 << way)
    assert snap["io_meta_write_bits_meta_coh_state"] == COH_BRANCH
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_data_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "probe",
        {
            "outcome": "hit_clean",
            "old_coh": "trunk",
            "probe_param": "toB",
            "need_data": probe_need_data,
            "wb_param": "TtoB",
            "has_data": expected_has_data,
            "wb_backpressure": 0,
            "meta_write": 1,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-007-PROBE-CLEAN-DATA")
async def test_probe_clean_unchanged_coh_skips_meta_write(env):
    set_index, way, tag, req_id = 13, 0, 0, 15
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    line_data = _line_from_bytes([(index * 29 + 1) & 0xFF for index in range(64)])
    env.preload_line(set_index, way, tag=tag, coh=COH_TRUNK, data=line_data)
    await _start(env)

    fields = _probe_fields(
        addr=addr, vaddr=vaddr, probe_param=PROBE_TO_T, probe_need_data=0, id=req_id
    )
    request = await env.send_probe(**fields)
    assert request.accepted is True
    await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    by_kind = {item.kind: item for item in responses}
    assert sorted(by_kind) == ["probe_resp", "wb"]
    snap = by_kind["wb"].snapshot
    assert snap["io_wb_bits_param"] == WB_PARAM_TTO_T
    assert snap["io_wb_bits_hasData"] == 0
    assert snap["io_wb_bits_voluntary"] == 0
    assert snap["io_wb_bits_addr"] == addr
    assert snap["io_meta_write_valid"] == 0
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_data_write_valid"] == 0
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "probe",
        {
            "outcome": "hit_clean",
            "old_coh": "trunk",
            "probe_param": "toT",
            "need_data": 0,
            "wb_param": "TtoT",
            "has_data": 0,
            "wb_backpressure": 0,
            "meta_write": 0,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-008-PROBE-MISS")
async def test_probe_miss_reports_ntoN(env):
    set_index, tag, req_id = 14, 0x888, 3
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    await _start(env)

    fields = _probe_fields(
        addr=addr, vaddr=vaddr, probe_param=PROBE_TO_T, probe_need_data=0, id=req_id
    )
    request = await env.send_probe(**fields)
    assert request.accepted is True
    await _advance_to_completion(env, request)
    responses = await _consume_responses(env, request)
    by_kind = {item.kind: item for item in responses}
    assert sorted(by_kind) == ["probe_resp", "wb"]
    snap = by_kind["wb"].snapshot
    assert snap["io_wb_bits_param"] == WB_PARAM_NTO_N
    assert snap["io_wb_bits_hasData"] == 0
    assert snap["io_wb_bits_voluntary"] == 0
    assert snap["io_wb_bits_addr"] == addr
    assert snap["io_meta_write_valid"] == 0
    assert snap["io_tag_write_valid"] == 0
    assert snap["io_data_write_valid"] == 0
    assert by_kind["probe_resp"].snapshot["io_probe_resp_valid"] == 1
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "probe",
        {
            "outcome": "miss",
            "old_coh": None,
            "probe_param": None,
            "need_data": None,
            "wb_param": "NtoN",
            "has_data": 0,
            "wb_backpressure": None,
            "meta_write": None,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-007-PROBE-CLEAN-DATA")
@pytest.mark.parametrize(
    "old_coh,probe_param,probe_need_data,expected_has_data,expect_meta",
    [
        (COH_DIRTY, PROBE_TO_B, 1, 1, 1),
        (COH_DIRTY, PROBE_TO_N, 1, 1, 1),
        (COH_TRUNK, PROBE_TO_N, 1, 1, 1),
        (COH_BRANCH, PROBE_TO_B, 0, 0, 0),
        (COH_BRANCH, PROBE_TO_N, 1, 1, 1),
    ],
    ids=["dirty-toB", "dirty-toN", "trunk-toN", "branch-toB", "branch-toN"],
)
async def test_probe_coh_param_matrix(
    env, old_coh, probe_param, probe_need_data, expected_has_data, expect_meta
):
    set_index, way, tag, req_id = 22, 3, 0, 31
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    line_data = _line_from_bytes([(index * 43 + 13) & 0xFF for index in range(64)])
    env.preload_line(set_index, way, tag=tag, coh=old_coh, data=line_data)
    await _start(env)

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
    snap = by_kind["wb"].snapshot
    new_coh, wb_param = PROBE_TRANSITIONS[(old_coh, probe_param)]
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
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "probe",
        {
            "outcome": "hit_dirty" if old_coh == COH_DIRTY else "hit_clean",
            "old_coh": {
                COH_DIRTY: "dirty",
                COH_TRUNK: "trunk",
                COH_BRANCH: "branch",
            }[old_coh],
            "probe_param": {
                PROBE_TO_T: "toT",
                PROBE_TO_B: "toB",
                PROBE_TO_N: "toN",
            }[probe_param],
            "need_data": probe_need_data,
            "wb_param": _WB_PARAM_NAMES[wb_param],
            "has_data": expected_has_data,
            "wb_backpressure": 0,
            "meta_write": expect_meta,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-009-REFILL-LOAD / S-FP-009-REFILL-STORE / S-FP-010-ERROR-FLAG
# ---------------------------------------------------------------------------


async def _run_refill_install(env, *, set_index, way, tag, cmd, source, miss_id,
                              req_id, pf_source, access, error_denied, error_corrupt,
                              refill_latency=0x1234):
    vaddr = _vaddr_for(set_index)
    addr = _addr_for(set_index, tag)
    line_data = _line_from_bytes([(index * 31 + 11) & 0xFF for index in range(64)])
    await _start(env)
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
    env.clear_control("replace_way")
    return snap, responses


@pytest.mark.api
@pytest.mark.scenario("S-FP-009-REFILL-LOAD")
async def test_refill_load_install(env):
    snap, _ = await _run_refill_install(
        env,
        set_index=15,
        way=2,
        tag=0xABC,
        cmd=CMD_M_XRD,
        source=LOAD_SOURCE,
        miss_id=3,
        req_id=7,
        pf_source=5,
        access=1,
        error_denied=0,
        error_corrupt=0,
    )
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_idx"] == 15
    assert snap["io_meta_write_bits_way_en"] == (1 << 2)
    assert snap["io_meta_write_bits_meta_coh_state"] == COH_TRUNK
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "refill",
        {
            "kind": "load_refill",
            "new_coh": "trunk",
            "error_flag": "none",
            "pf_source": None,
            "access_flag": None,
            "tag_data_write": 1,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-009-REFILL-STORE")
async def test_refill_store_install(env):
    snap, _ = await _run_refill_install(
        env,
        set_index=16,
        way=1,
        tag=0xABD,
        cmd=CMD_M_XWR,
        source=STORE_SOURCE,
        miss_id=4,
        req_id=8,
        pf_source=2,
        access=0,
        error_denied=0,
        error_corrupt=0,
    )
    assert snap["io_meta_write_valid"] == 1
    assert snap["io_meta_write_bits_idx"] == 16
    assert snap["io_meta_write_bits_way_en"] == (1 << 1)
    assert snap["io_meta_write_bits_meta_coh_state"] == COH_DIRTY
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "refill",
        {
            "kind": "store_refill",
            "new_coh": "dirty",
            "error_flag": "none",
            "pf_source": None,
            "access_flag": None,
            "tag_data_write": 1,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-010-ERROR-FLAG")
@pytest.mark.parametrize(
    "error_denied,error_corrupt",
    [(1, 0), (0, 1), (0, 0)],
    ids=["denied", "corrupt", "clear"],
)
async def test_refill_error_flag_passthrough(env, error_denied, error_corrupt):
    snap, _ = await _run_refill_install(
        env,
        set_index=17,
        way=3,
        tag=0xABE,
        cmd=CMD_M_XRD,
        source=LOAD_SOURCE,
        miss_id=5,
        req_id=9,
        pf_source=5,
        access=0,
        error_denied=error_denied,
        error_corrupt=error_corrupt,
    )
    assert snap["io_error_flag_write_valid"] == 1
    assert snap["io_meta_write_valid"] == 1
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    error_flag = (
        "denied" if error_denied else "corrupt" if error_corrupt else "none"
    )
    env.sample_coverage(
        "refill",
        {
            "kind": "load_refill",
            "new_coh": "trunk",
            "error_flag": error_flag,
            "pf_source": None,
            "access_flag": None,
            "tag_data_write": 1,
        },
    )


# ---------------------------------------------------------------------------
# S-FP-011-PREFETCH-HIT / S-FP-011-PREFETCH-MISS
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-FP-011-PREFETCH-HIT")
async def test_prefetch_hit_writes_only_access_flag(env):
    set_index, way, tag = 18, 1, 0
    vaddr = _vaddr_for(set_index)
    paddr = _addr_for(set_index, tag)
    line_data = _line_from_bytes([(index * 37 + 3) & 0xFF for index in range(64)])
    env.preload_line(set_index, way, tag=tag, coh=COH_TRUNK, data=line_data)
    await _start(env)

    request = await env.send_prefetch(
        paddr=paddr, vaddr=vaddr, pf_source_value=5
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
    assert status["accepted"] == 1 and status["completed"] == 1
    assert status["outstanding"] == 0
    env.sample_coverage(
        "refill",
        {
            "kind": "prefetch_hit",
            "new_coh": None,
            "error_flag": None,
            "pf_source": None,
            "access_flag": 1,
            "tag_data_write": 0,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-FP-011-PREFETCH-MISS")
@pytest.mark.parametrize("pf_source_value", [0, 6], ids=["pf-zero", "pf-nonzero"])
async def test_prefetch_miss_request_and_refill_flags(env, pf_source_value):
    set_index, tag = 19, 0x99
    vaddr = _vaddr_for(set_index)
    paddr = _addr_for(set_index, tag)
    line_data = _line_from_bytes([(index * 41 + 7) & 0xFF for index in range(64)])
    await _start(env)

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

    # MissQueue role installs the matching refill with prefetch source/access.
    way = 3
    miss_id = 2
    env.set_control("replace_way", way)
    env.provide_refill_info(
        store_data=line_data,
        store_mask=MASK_ALL_ONES_64,
        miss_param=0,
        error_tl_denied=0,
        error_tl_corrupt=0,
        refill_latency=0x55,
    )
    refill_fields = _refill_fields(
        addr=paddr,
        vaddr=vaddr,
        cmd=CMD_M_PFR,
        source=PREFETCH_SOURCE,
        miss_id=miss_id,
        way=way,
        id=9,
        pf_source=pf_source_value,
        access=1,
    )
    refill = await env.send_refill(**refill_fields)
    assert refill.accepted is True
    await _advance_to_completion(env, refill)
    refill_responses = await _consume_responses(env, refill)
    assert [item.kind for item in refill_responses] == ["s3_refill_resp"]
    refill_snap = refill_responses[0].snapshot
    assert refill_snap["io_prefetch_flag_write_valid"] == 1
    assert refill_snap["io_prefetch_flag_write_bits_source"] == pf_source_value
    assert refill_snap["io_access_flag_write_valid"] == 1
    assert refill_snap["io_access_flag_write_bits_flag"] == 1
    assert refill_snap["io_meta_write_bits_meta_coh_state"] == COH_TRUNK
    assert refill_snap["io_tag_write_bits_tag"] == tag
    env.clear_control("replace_way")
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status["accepted"] == 2 and status["completed"] == 2
    assert status["outstanding"] == 0
    env.sample_coverage(
        "refill",
        {
            "kind": "prefetch_miss",
            "new_coh": None,
            "error_flag": None,
            "pf_source": pf_source_value,
            "access_flag": 1,
            "tag_data_write": 1,
        },
    )
