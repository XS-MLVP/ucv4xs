"""Independent row/lane/byte model and shared scenario helpers for Sbuffer tests.

The model is derived only from the port transaction contract and the accepted
enqueue history.  It does not read DUT internal state, slot indices or PLRU
order.  Write requests are paired to model rows by their exported line identity
(ptag/vtag) and checked byte-by-byte against the model mask/data.
"""

from __future__ import annotations

from dataclasses import dataclass

from ut_project.coverage import sample_group


@dataclass
class Row:
    """One modeled Sbuffer line identified by physical/virtual line tags."""

    ptag: int
    vtag: int
    mask: int = 0
    data: int = 0
    inflight: bool = False


class SbufferModel:
    """Independent accepted-store history model."""

    def __init__(self):
        self.rows = []
        self.sampled_fire_serials = set()

    def find_active(self, ptag):
        """Return the active (non-inflight) modeled row for ptag, if any."""
        for row in self.rows:
            if row.ptag == ptag and not row.inflight:
                return row
        return None

    def find_key(self, ptag, vtag):
        matches = [
            row for row in self.rows if row.ptag == ptag and row.vtag == vtag
        ]
        if not matches:
            return None
        if len(matches) != 1:
            raise AssertionError(
                f"ambiguous model rows for ptag={ptag:#x} vtag={vtag:#x}"
            )
        return matches[0]

    def row_keys(self):
        return [(row.ptag, row.vtag) for row in self.rows]

    def accept(self, request):
        """Apply one accepted enqueue request using independent byte rules."""
        ptag = request["addr"] >> 6
        vtag = request["vaddr"] >> 6
        row = self.find_active(ptag)
        if row is None:
            row = Row(ptag=ptag, vtag=vtag)
            self.rows.append(row)
        self.apply_bytes(row, request)
        return row

    def apply_bytes(self, row, request):
        """Apply mask/data/wline bytes to a modeled row (port order enforced)."""
        lane = (request["addr"] >> 4) & 0x3
        if request["wline"]:
            part = request["data"] & ((1 << 128) - 1)
            data = 0
            for index in range(4):
                data |= part << (128 * index)
            row.data = data
            row.mask = (1 << 64) - 1
            return
        mask = request["mask"] & 0xFFFF
        data = request["data"] & ((1 << 128) - 1)
        base = lane * 16
        for byte in range(16):
            if (mask >> byte) & 1:
                line_byte = base + byte
                row.mask |= 1 << line_byte
                value = (data >> (8 * byte)) & 0xFF
                row.data = (row.data & ~(0xFF << (8 * line_byte))) | (
                    value << (8 * line_byte)
                )

    def expected_payload(self, row, actual_id):
        """Build the expected dcache.req payload for one modeled row."""
        return {
            "vaddr": row.vtag << 6,
            "addr": row.ptag << 6,
            "mask": row.mask,
            "data": row.data,
            "id": actual_id,
        }


def _classify_write_shape(request):
    """Classify accepted request mask/data/addr for FC-ENQ-04 write_shape."""
    if request["wline"]:
        return "wline_full_row"
    mask = request["mask"] & 0xFFFF
    if mask == 0:
        return "no_bytes"
    if mask == 0xFFFF:
        return "whole_lane"
    if mask.bit_count() == 1:
        return "single_byte"
    low = (mask & -mask).bit_length() - 1
    shifted = mask >> low
    contiguous = (shifted & (shifted + 1)) == 0
    if not contiguous:
        return "sparse_cross_byte"
    if (request["addr"] & 0xF) != 0:
        return "addr_low_nibble_varied"
    return "partial_contiguous"


def _sample_accepted_request(model, port, request):
    """Sample FC-ENQ-02/FC-ENQ-04 from accepted request history before update."""
    ptag = request["addr"] >> 6
    if model.find_active(ptag) is not None:
        action = "merge_active_row"
    elif any(row.ptag == ptag and row.inflight for row in model.rows):
        action = "same_ptag_inflight_new_row"
    else:
        action = "insert_new_row"
    sample_group("FC-ENQ-02", {"row_action": action})
    lane = (request["addr"] >> 4) & 0x3
    shape = _classify_write_shape(request)
    if request["wline"]:
        wline = 1 if request["data"] == 0 else "wline_nonzero"
    else:
        wline = 0
    sample_group(
        "FC-ENQ-04",
        {
            "lane_selection": lane,
            "write_shape": shape,
            "wline_mode": wline,
        },
    )


def audit_payload_matches_model(payload, expected):
    """Independent byte comparison used for observed coverage classification."""
    if payload["vaddr"] != expected["vaddr"] or payload["addr"] != expected["addr"]:
        return False
    mask = expected["mask"]
    if payload["mask"] != mask:
        return False
    for byte in range(64):
        if (mask >> byte) & 1:
            if ((payload["data"] >> (8 * byte)) & 0xFF) != (
                (expected["data"] >> (8 * byte)) & 0xFF
            ):
                return False
    return True


def audit_forward_matches(actual, expected):
    """Independent comparison of an observed forward response to model expected."""
    if actual["valid"] != int(expected["valid"]):
        return False
    if actual["matchInvalid"] != int(expected.get("matchInvalid", 0)):
        return False
    if actual["mask"] != int(expected["mask"]):
        return False
    mask = int(expected["mask"])
    data = int(expected.get("data", 0))
    for byte in range(16):
        if (mask >> byte) & 1:
            if ((actual["data"] >> (8 * byte)) & 0xFF) != (
                (data >> (8 * byte)) & 0xFF
            ):
                return False
    return True


def sample_forward_observation(
    env,
    snapshot,
    path_lane,
    s0_vaddr,
    s1_paddr,
    model,
    *,
    concurrency="not_concurrent",
):
    """Sample FC-FWD-01 from one observed s2 response and the row model."""
    actual = env.read_forward(snapshot, path_lane)
    if actual["valid"] != 1:
        return
    s0_vtag = s0_vaddr >> 6
    matching = [row for row in model.rows if row.vtag == s0_vtag]
    active = [row for row in matching if not row.inflight]
    if not matching:
        if actual["mask"] != 0:
            return
        hit = "no_hit_mask_zero"
    elif active:
        if actual["mask"] == 0:
            return
        hit = "hit_active_row"
    else:
        if actual["mask"] == 0:
            return
        hit = "hit_inflight_row"
    lane = (s1_paddr >> 4) & 0x3
    sample_group(
        "FC-FWD-01",
        {
            "forward_hit": hit,
            "forward_lane": lane,
            "forward_concurrency": concurrency,
        },
    )


def _sample_write_feature(model, response, expected_row):
    """Sample FC-WRITE-02 from the observed fired payload and row model."""
    if response.fire_serial in model.sampled_fire_serials:
        return
    model.sampled_fire_serials.add(response.fire_serial)
    payload = response.payload
    mask = payload["mask"]
    if mask == (1 << 64) - 1 and payload["data"] == 0:
        shape = "wline_zero_full_row"
    elif mask.bit_count() == 1:
        shape = "single_byte"
    else:
        lanes = {byte // 16 for byte in range(64) if (mask >> byte) & 1}
        shape = "cross_lane" if len(lanes) > 1 else "partial_mask"
    other_same = any(
        row is not expected_row and row.ptag == expected_row.ptag
        for row in model.rows
    )
    block = "same_block" if other_same else "different_block"
    sample_group(
        "FC-WRITE-02",
        {"payload_shape": shape, "block_relation": block},
    )


def line_addr(ptag, lane=0, byte_offset=0):
    return (ptag << 6) | (lane << 4) | (byte_offset & 0xF)


def line_vaddr(vtag, lane=0, byte_offset=0):
    return (vtag << 6) | (lane << 4) | (byte_offset & 0xF)


def enqueue_req(ptag, vtag, lane, mask, data, *, byte_offset=0, wline=0):
    """Build one legal enqueue request with distinguishable line tags."""
    return {
        "vaddr": line_vaddr(vtag, lane, byte_offset),
        "addr": line_addr(ptag, lane, byte_offset),
        "mask": mask,
        "data": data,
        "wline": wline,
    }


async def accept_enqueue(env, model, port, request, timeout_seconds=2.0):
    """Send one enqueue, require real acceptance, then update the model."""
    record = await env.send_enqueue(
        port, **request, timeout_seconds=timeout_seconds
    )
    if record.accepted:
        sample_group(
            "FC-ENQ-01",
            {"accept_pattern": "port0_only" if port == 0 else "port1_only"},
        )
        _sample_accepted_request(model, port, request)
        model.accept(request)
    assert record.accepted is True
    assert record.port == port
    assert record.request == request
    return record


async def accept_enqueue_pair(env, model, req0, req1, timeout_seconds=2.0):
    """Offer both ports on the same cycle, require acceptance, update model."""
    records = await env.send_enqueue_pair(req0, req1)
    if len(records) == 2 and records[0].accepted and records[1].accepted:
        sample_group("FC-ENQ-01", {"accept_pattern": "dual_same_cycle"})
        ptag0, ptag1 = req0["addr"] >> 6, req1["addr"] >> 6
        lane0 = (req0["addr"] >> 4) & 0x3
        lane1 = (req1["addr"] >> 4) & 0x3
        if ptag0 != ptag1:
            kind = "different_ptag"
        elif lane0 != lane1:
            kind = "same_ptag_different_lane"
        elif (req0["mask"] & req1["mask"]) != 0:
            kind = "same_ptag_overlap_port1_wins"
        else:
            kind = "same_ptag_disjoint_bytes"
        sample_group("FC-ENQ-03", {"dual_port_overlap": kind})
        _sample_accepted_request(model, 0, req0)
        model.accept(req0)
        _sample_accepted_request(model, 1, req1)
        model.accept(req1)
    assert len(records) == 2
    assert records[0].accepted is True and records[0].port == 0
    assert records[1].accepted is True and records[1].port == 1
    return records


async def offer_ports_cycle(env, requests, extra_updates=None):
    """Drive valid/payload on one or both ports for exactly one cycle.

    Returns (last_cycle_record, accepted_by_port).  Acceptance is decided from
    the pre-edge ready snapshot at the actual rising edge, not from post-edge
    state.
    """
    updates = {} if extra_updates is None else dict(extra_updates)
    for port, request in requests.items():
        group = f"in_req{port}"
        if group in updates:
            raise ValueError(f"duplicate update for {group}")
        values = {"valid": 1}
        values.update(request)
        updates[group] = values
    rec = await env.cycle(updates)
    accepted = {
        port: env.read_port_ready(rec["pre_outputs"], port) == 1
        for port in requests
    }
    return rec, accepted


async def deassert_ports_cycle(env, ports, extra_updates=None):
    """Deassert valid on the given ports for the next driven cycle."""
    updates = {} if extra_updates is None else dict(extra_updates)
    for port in ports:
        group = f"in_req{port}"
        updates[group] = {"valid": 0}
    return await env.cycle(updates)


def check_write(env, ut_check, matrix_id, response, model, expected_row=None):
    """Pair one real dcache.req fire with a model row and compare payload."""
    payload = response.payload
    key = (payload["addr"] >> 6, payload["vaddr"] >> 6)
    if expected_row is None:
        expected_row = model.find_key(*key)
        if expected_row is None:
            ut_check(
                matrix_id,
                expected={"row_keys": sorted(model.row_keys())},
                actual={"observed_row": key},
            )
            raise AssertionError(f"write row {key} is not in model rows")
    actual_id = payload["id"]
    _sample_write_feature(model, response, expected_row)
    assert 0 <= actual_id <= 15, f"dcache.req.id out of legal range: {actual_id}"
    expected = model.expected_payload(expected_row, actual_id)
    env.check_response(response, expected, matrix_id)
    expected_row.inflight = True
    return expected_row


def check_flags(env, ut_check, matrix_id, snapshot, *, sbempty, sbFull, flush_empty):
    """Compare the three registered flags against independent model outputs."""
    env.checker.check_flags(
        snapshot,
        {
            "sbempty": int(sbempty),
            "sbFull": int(sbFull),
            "flush_empty": int(flush_empty),
        },
        matrix_id,
    )


def check_ready(env, ut_check, matrix_id, snapshot, port, expected):
    """Compare one enqueue port ready output against the model."""
    actual = env.read_port_ready(snapshot, port)
    ut_check(
        matrix_id,
        expected={"ready": int(expected)},
        actual={"ready": actual},
    )


async def observe_dcache_valid(env, max_cycles=8):
    """Advance cycles without firing until a held dcache.req.valid is seen."""
    last = None
    for _ in range(max_cycles):
        last = await env.cycle()
        if env.read_dcache_valid(last["outputs"]) == 1:
            return last
    raise AssertionError("dcache.req.valid was not observed in window")


async def drain_and_release_all(
    env,
    model,
    *,
    timeout_seconds=2.0,
    compare=None,
):
    """Force all remaining model rows out, compare optionally, then release."""
    await env.cycle({"dcache": {"req_ready": 1}})
    await env.pulse_flush(is_cmo=0, cycles=1)
    pending_rows = list(model.rows)
    responses = []
    for _ in range(len(pending_rows)):
        responses.append(
            await env.receive_dcache_req(timeout_seconds=timeout_seconds)
        )
    if compare is not None:
        ut_check, matrix_id = compare
        seen = []
        for response in responses:
            row = check_write(env, ut_check, matrix_id, response, model)
            seen.append((row.ptag, row.vtag))
        expected_keys = sorted((row.ptag, row.vtag) for row in pending_rows)
        if sorted(seen) != expected_keys:
            ut_check(
                matrix_id,
                expected={"rows": expected_keys},
                actual={"rows": sorted(seen)},
            )
            raise AssertionError("write response identities did not match rows")
    for response in responses:
        await env.pulse_hit_resp(response.payload["id"] & 0xF)
    for _ in range(4):
        await env.cycle()
    model.rows.clear()
    return responses


async def fill_rows(env, model, count=16, *, req_ready=0):
    """Reset is done by caller; fill distinct ptag/vtag rows sequentially."""
    if req_ready is not None:
        await env.cycle({"dcache": {"req_ready": int(req_ready)}})
    for index in range(count):
        ptag = 0x100 + index
        vtag = 0x200 + index
        lane = index % 4
        mask = 1 << (index % 16)
        data = ((0x10 + index) & 0xFF) << (8 * (index % 16))
        request = enqueue_req(ptag, vtag, lane, mask, data)
        await accept_enqueue(env, model, 0, request)
    return model


DEFAULT_INPUTS = {
    "in_req0": {
        "valid": 0,
        "vaddr": 0,
        "data": 0,
        "mask": 0,
        "addr": 0,
        "wline": 0,
    },
    "in_req1": {
        "valid": 0,
        "vaddr": 0,
        "data": 0,
        "mask": 0,
        "addr": 0,
        "wline": 0,
    },
    "dcache": {
        "req_ready": 1,
        "hit_resp_valid": 0,
        "hit_resp_id": 0,
        "replay_resp_valid": 0,
        "replay_resp_id": 0,
    },
    "forward0": {"s0_valid": 0, "s0_vaddr": 0, "s1_paddr": 0, "s1_kill": 0},
    "forward1": {"s0_valid": 0, "s0_vaddr": 0, "s1_paddr": 0, "s1_kill": 0},
    "forward2": {"s0_valid": 0, "s0_vaddr": 0, "s1_paddr": 0, "s1_kill": 0},
    "parent": {
        "sqempty": 1,
        "mshr_store_empty": 1,
        "flush_valid": 0,
        "flush_isCmo": 0,
    },
    "cfg": {"sbufferTimeout": (1 << 22) - 1, "force_write": 0},
}


async def reset_clean(env, cycles=2):
    """Drive default inputs for one edge, then reset the DUT cleanly."""
    await env.cycle({group: dict(values) for group, values in DEFAULT_INPUTS.items()})
    return await env.reset(cycles=cycles)


def forward_expected(model, s0_vaddr, s1_paddr, kill=0):
    """Compute expected forward lane response from live model rows."""
    s0_vtag = s0_vaddr >> 6
    s1_ptag = s1_paddr >> 6
    lane = (s1_paddr >> 4) & 0x3
    matching = [row for row in model.rows if row.vtag == s0_vtag]
    active = [row for row in matching if not row.inflight]
    inflight = [row for row in matching if row.inflight]
    row = active[0] if active else (inflight[0] if inflight else None)
    if row is None:
        mask = 0
        data = 0
    else:
        mask = (row.mask >> (16 * lane)) & 0xFFFF
        data = (row.data >> (128 * lane)) & ((1 << 128) - 1)
    mismatch = 0
    if not kill:
        for item in model.rows:
            vmatch = item.vtag == s0_vtag
            pmatch = item.ptag == s1_ptag
            if vmatch != pmatch:
                mismatch = 1
                break
    return {
        "valid": 1,
        "mask": mask,
        "data": data,
        "matchInvalid": mismatch,
    }


async def drive_forward_concurrent(env, requests):
    """Drive s0 at T and matching s1 at T+1 for one or more lanes."""
    updates0 = {}
    for lane, request in requests.items():
        updates0[f"forward{lane}"] = {
            "s0_valid": 1,
            "s0_vaddr": request["s0_vaddr"],
            "s1_paddr": 0,
            "s1_kill": 0,
        }
    rec0 = await env.cycle(updates0)
    updates1 = {}
    for lane, request in requests.items():
        updates1[f"forward{lane}"] = {
            "s0_valid": 0,
            "s0_vaddr": 0,
            "s1_paddr": request["s1_paddr"],
            "s1_kill": int(request.get("s1_kill", 0)),
        }
    rec1 = await env.cycle(updates1)
    return rec0, rec1
