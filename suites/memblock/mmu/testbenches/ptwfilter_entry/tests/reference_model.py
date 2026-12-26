"""Independent cycle-accurate reference model for PTWFilterEntry_1.

The model is written only from ``PTWFilterEntry_1/component_spec.md`` and the
verification specification.  It never reads DUT internals: it keeps its own
16-slot table, sent history and fast-return history, predicts the combinational
outputs before each rising edge, and advances its own state on the edge.

Gated outputs follow the observation contract:
- Issue payload is only meaningful when ``io_ptw_req_0_valid == 1``.
- Result id/replay/attributes are only meaningful when ``io_hint_resp_valid == 1``.
- Notice id is only meaningful when ``io_fastHint_valid == 1``.
"""

from __future__ import annotations

ZERO_LANE = {
    "valid": 0,
    "vpn": 0,
    "s2xlate": 0,
    "get_gpa": 0,
    "from_hw_prefetch": 0,
}

ZERO_REPLY = {
    "valid": 0,
    "s2xlate": 0,
    "s1_entry_tag": 0,
    "s1_entry_asid": 0,
    "s1_entry_vmid": 0,
    "s1_entry_n": 0,
    "s1_entry_perm_g": 0,
    "s1_entry_level": 0,
    "s1_addr_low": 0,
    "valididx": 0,
    "s2_entry_tag": 0,
    "s2_entry_vmid": 0,
    "s2_entry_n": 0,
    "s2_entry_level": 0,
}

ZERO_EARLY = {
    "valid": 0,
    "s2xlate": 0,
    "s1_entry_tag": 0,
    "s1_addr_low": 0,
    "s2_entry_tag": 0,
}

ZERO_CONTEXT = {
    "satp_asid": 0,
    "vsatp_asid": 0,
    "hgatp_vmid": 0,
}

OUTPUT_KEYS = (
    "io_ptw_req_0_valid",
    "io_ptw_req_0_bits_vpn",
    "io_ptw_req_0_bits_s2xlate",
    "io_hint_req_0_id",
    "io_hint_req_0_full",
    "io_hint_req_1_id",
    "io_hint_req_1_full",
    "io_hint_req_2_id",
    "io_hint_req_2_full",
    "io_refill",
    "io_hint_resp_valid",
    "io_hint_resp_bits_id",
    "io_hint_resp_bits_replay_all",
    "io_getGpa",
    "io_fromHwPrefetch",
    "io_fastHint_valid",
    "io_fastHint_bits_id",
)


def _prefix_match(vpn, addr, level, n_flag, valididx, mode):
    if level == 0:
        if n_flag:
            return (vpn >> 4) == (addr >> 4)
        if mode == 0:
            return (vpn >> 3) == (addr >> 3) and ((valididx >> (vpn & 7)) & 1) == 1
        return vpn == addr
    if level == 1:
        return (vpn >> 9) == (addr >> 9)
    if level == 2:
        return (vpn >> 18) == (addr >> 18)
    return (vpn >> 27) == (addr >> 27)


def reply_matches(vpn, mode, reply, context):
    if mode != reply["s2xlate"]:
        return False
    if mode == 0:
        level = reply["s1_entry_level"]
        n_flag = reply["s1_entry_n"]
        addr = (reply["s1_entry_tag"] << 3) | reply["s1_addr_low"]
        context_ok = (
            reply["s1_entry_asid"] == context["satp_asid"]
            or reply["s1_entry_perm_g"] == 1
        )
        return context_ok and _prefix_match(
            vpn, addr, level, n_flag, reply["valididx"], 0
        )
    if mode == 1:
        level = reply["s1_entry_level"]
        n_flag = reply["s1_entry_n"]
        addr = (reply["s1_entry_tag"] << 3) | reply["s1_addr_low"]
        context_ok = (
            reply["s1_entry_vmid"] == context["hgatp_vmid"]
            and (
                reply["s1_entry_asid"] == context["vsatp_asid"]
                or reply["s1_entry_perm_g"] == 1
            )
        )
        return context_ok and _prefix_match(
            vpn, addr, level, n_flag, reply["valididx"], 1
        )
    if mode == 2:
        level = reply["s2_entry_level"]
        n_flag = reply["s2_entry_n"]
        addr = reply["s2_entry_tag"]
        context_ok = reply["s2_entry_vmid"] == context["hgatp_vmid"]
        return context_ok and _prefix_match(
            vpn, addr, level, n_flag, reply["valididx"], 2
        )
    level = min(reply["s1_entry_level"], reply["s2_entry_level"])
    n_flag = 1 if (
        (reply["s1_entry_n"] and reply["s2_entry_level"] != 0)
        or (reply["s2_entry_n"] and reply["s1_entry_level"] != 0)
        or (reply["s1_entry_n"] and reply["s2_entry_n"])
    ) else 0
    addr = (reply["s1_entry_tag"] << 3) | reply["s1_addr_low"]
    context_ok = (
        reply["s1_entry_vmid"] == context["hgatp_vmid"]
        and (
            reply["s1_entry_asid"] == context["vsatp_asid"]
            or reply["s1_entry_perm_g"] == 1
        )
    )
    return context_ok and _prefix_match(vpn, addr, level, n_flag, reply["valididx"], 3)


class RefModel:
    def __init__(self):
        self.slots = [None] * 16
        self.fast_mask = 0
        self.fast_valid = 0

    def clear(self):
        self.slots = [None] * 16
        self.fast_mask = 0
        self.fast_valid = 0

    def _lane_inputs(self, ingress):
        lanes = [dict(ZERO_LANE) for _ in range(4)]
        for request in ingress:
            lanes[request.lane] = {
                "valid": request.valid,
                "vpn": request.vpn,
                "s2xlate": request.s2xlate,
                "get_gpa": request.get_gpa,
                "from_hw_prefetch": request.from_hw_prefetch,
            }
        return lanes

    def _reply_inputs(self, reply):
        if reply is None:
            return dict(ZERO_REPLY)
        return {
            "valid": reply.valid,
            "s2xlate": reply.s2xlate,
            "s1_entry_tag": reply.s1_entry_tag,
            "s1_entry_asid": reply.s1_entry_asid,
            "s1_entry_vmid": reply.s1_entry_vmid,
            "s1_entry_n": reply.s1_entry_n,
            "s1_entry_perm_g": reply.s1_entry_perm_g,
            "s1_entry_level": reply.s1_entry_level,
            "s1_addr_low": reply.s1_addr_low,
            "valididx": reply.valididx,
            "s2_entry_tag": reply.s2_entry_tag,
            "s2_entry_vmid": reply.s2_entry_vmid,
            "s2_entry_n": reply.s2_entry_n,
            "s2_entry_level": reply.s2_entry_level,
        }

    def _early_inputs(self, early):
        if early is None:
            return dict(ZERO_EARLY)
        return {
            "valid": early.valid,
            "s2xlate": early.s2xlate,
            "s1_entry_tag": early.s1_entry_tag,
            "s1_addr_low": early.s1_addr_low,
            "s2_entry_tag": early.s2_entry_tag,
        }

    def step(
        self,
        *,
        ingress=(),
        reply=None,
        early=None,
        context=None,
        issue_ready=0,
        flush=0,
        reset=0,
    ):
        raw_slots = [dict(slot) if slot is not None else None for slot in self.slots]
        raw_fast_mask = self.fast_mask
        raw_fast_valid = self.fast_valid
        lanes = self._lane_inputs(ingress)
        reply_in = self._reply_inputs(reply)
        early_in = self._early_inputs(early)
        ctx = dict(ZERO_CONTEXT)
        if context is not None:
            ctx = {
                "satp_asid": context.satp_asid,
                "vsatp_asid": context.vsatp_asid,
                "hgatp_vmid": context.hgatp_vmid,
            }

        if reset:
            slots = [None] * 16
            fast_mask = 0
            fast_valid = 0
        else:
            slots = [dict(slot) if slot is not None else None for slot in self.slots]
            fast_mask = self.fast_mask
            fast_valid = self.fast_valid

        eff_slots = [dict(slot) if slot is not None else None for slot in slots]
        reply_valid = reply_in["valid"]

        entry_match = [False] * 16
        if reply_valid:
            for slot_index in range(16):
                slot = slots[slot_index]
                if slot is not None and reply_matches(
                    slot["vpn"], slot["s2xlate"], reply_in, ctx
                ):
                    entry_match[slot_index] = True

        cand_match = [False] * 4
        if reply_valid:
            for lane_index in range(4):
                cand_match[lane_index] = reply_matches(
                    lanes[lane_index]["vpn"],
                    lanes[lane_index]["s2xlate"],
                    reply_in,
                    ctx,
                )

        hits = [index for index in range(16) if entry_match[index]]
        refill = 1 if hits else 0
        hint_resp_valid = refill
        response_id = hits[0] if hits else 0
        replay_all = 1 if len(hits) >= 2 else 0
        if reply_valid and hits:
            get_gpa = slots[response_id]["get_gpa"]
            from_hw_prefetch = slots[response_id]["from_hw_prefetch"]
        elif reply_valid and slots[0] is not None:
            get_gpa = slots[0]["get_gpa"]
            from_hw_prefetch = slots[0]["from_hw_prefetch"]
        else:
            get_gpa = 0
            from_hw_prefetch = 0

        tickets = {}
        enq = [None] * 4
        lane_diag = []
        for lane_index in range(4):
            lane = lanes[lane_index]
            group_full = all(
                slots[4 * lane_index + offset] is not None for offset in range(4)
            )
            existing = None
            for slot_index in range(16):
                slot = slots[slot_index]
                if (
                    slot is not None
                    and slot["vpn"] == lane["vpn"]
                    and slot["s2xlate"] == lane["s2xlate"]
                ):
                    existing = slot_index
                    break
            duplicate_of = None
            for earlier in range(lane_index):
                if (
                    lanes[earlier]["valid"]
                    and lanes[earlier]["vpn"] == lane["vpn"]
                    and lanes[earlier]["s2xlate"] == lane["s2xlate"]
                ):
                    duplicate_of = earlier
                    break
            if duplicate_of is not None:
                idx = enq[duplicate_of]["idx"]
                canenq = enq[duplicate_of]["canenq"]
                enqvalid = False
            else:
                canenq = not group_full
                enqvalid = bool(lane["valid"]) and existing is None and not cand_match[lane_index] and canenq
                if enqvalid:
                    idx = next(
                        4 * lane_index + offset
                        for offset in range(4)
                        if slots[4 * lane_index + offset] is None
                    )
                else:
                    idx = existing if existing is not None else 0
            full = (0 if canenq else 1) | (1 if cand_match[lane_index] else 0)
            enq[lane_index] = {
                "valid": enqvalid,
                "idx": idx,
                "full": full,
                "canenq": canenq,
            }
            tickets[lane_index] = (idx, full)
            if not lane["valid"]:
                outcome = "invalid_lane"
            elif existing is not None:
                outcome = "dup_existing"
            elif duplicate_of is not None:
                outcome = "dup_same_cycle"
            elif cand_match[lane_index]:
                outcome = "resp_suppressed"
            elif not canenq:
                outcome = "full_reject"
            else:
                outcome = "new_alloc"
            lane_diag.append({
                "lane": lane_index,
                "valid": lane["valid"],
                "vpn": lane["vpn"],
                "s2xlate": lane["s2xlate"],
                "get_gpa": lane["get_gpa"],
                "from_hw_prefetch": lane["from_hw_prefetch"],
                "group_full": group_full,
                "existing": existing,
                "duplicate_of": duplicate_of,
                "cand_match": cand_match[lane_index],
                "canenq": canenq,
                "enqvalid": enqvalid,
                "idx": idx,
                "full": full,
                "outcome": outcome,
            })

        pending = [
            index for index in range(16)
            if slots[index] is not None and not slots[index]["sent"]
        ]
        issue_valid = 1 if pending else 0
        issue_idx = pending[0] if pending else 0
        issue_vpn = slots[issue_idx]["vpn"] if pending else 0
        issue_s2xlate = slots[issue_idx]["s2xlate"] if pending else 0

        notice_valid = 1 if (fast_valid and fast_mask != 0 and not flush) else 0
        notice_id = 0
        for index in range(16):
            if (fast_mask >> index) & 1:
                notice_id |= index

        outputs = {
            "io_ptw_req_0_valid": issue_valid,
            "io_ptw_req_0_bits_vpn": issue_vpn,
            "io_ptw_req_0_bits_s2xlate": issue_s2xlate,
            "io_hint_req_0_id": tickets[0][0],
            "io_hint_req_0_full": tickets[0][1],
            "io_hint_req_1_id": tickets[1][0],
            "io_hint_req_1_full": tickets[1][1],
            "io_hint_req_2_id": tickets[2][0],
            "io_hint_req_2_full": tickets[2][1],
            "io_refill": refill,
            "io_hint_resp_valid": hint_resp_valid,
            "io_hint_resp_bits_id": response_id,
            "io_hint_resp_bits_replay_all": replay_all,
            "io_getGpa": get_gpa,
            "io_fromHwPrefetch": from_hw_prefetch,
            "io_fastHint_valid": notice_valid,
            "io_fastHint_bits_id": notice_id,
        }

        diag = {
            "raw_slots": raw_slots,
            "eff_slots": eff_slots,
            "raw_fast_mask": raw_fast_mask,
            "raw_fast_valid": raw_fast_valid,
            "lanes": lane_diag,
            "lane_inputs": [dict(lane) for lane in lanes],
            "entry_match": list(entry_match),
            "cand_match": list(cand_match),
            "hits": list(hits),
            "pending": list(pending),
            "issue_valid": issue_valid,
            "issue_idx": issue_idx,
            "reply_in": dict(reply_in),
            "early_in": dict(early_in),
            "context": dict(ctx),
        }
        self.last_diag = diag
        if reset:
            self.clear()
            return outputs

        new_slots = [None] * 16
        for slot_index in range(16):
            slot = slots[slot_index]
            if slot is None:
                continue
            if flush or (reply_valid and entry_match[slot_index]):
                continue
            new_slots[slot_index] = dict(slot)

        if issue_valid and issue_ready and new_slots[issue_idx] is not None:
            new_slots[issue_idx]["sent"] = 1

        if not flush:
            for lane_index in range(4):
                if enq[lane_index]["valid"]:
                    lane = lanes[lane_index]
                    new_slots[enq[lane_index]["idx"]] = {
                        "vpn": lane["vpn"],
                        "s2xlate": lane["s2xlate"],
                        "get_gpa": lane["get_gpa"],
                        "from_hw_prefetch": lane["from_hw_prefetch"],
                        "sent": 0,
                    }

        if early_in["valid"]:
            fast_mode = early_in["s2xlate"]
            fast_vpn = (
                early_in["s2_entry_tag"]
                if fast_mode == 2
                else ((early_in["s1_entry_tag"] << 3) | early_in["s1_addr_low"])
            )
            new_mask = 0
            for slot_index in range(16):
                slot = slots[slot_index]
                if (
                    slot is not None
                    and slot["s2xlate"] == fast_mode
                    and slot["vpn"] == fast_vpn
                ):
                    new_mask |= 1 << slot_index
            new_fast_mask = new_mask
            new_fast_valid = 0 if flush else 1
        else:
            new_fast_mask = self.fast_mask
            new_fast_valid = 0

        self.slots = new_slots
        self.fast_mask = new_fast_mask
        self.fast_valid = new_fast_valid
        return outputs


def project_actual(exchange):
    return {
        "io_ptw_req_0_valid": exchange.issue.valid,
        "io_ptw_req_0_bits_vpn": exchange.issue.vpn,
        "io_ptw_req_0_bits_s2xlate": exchange.issue.s2xlate,
        "io_hint_req_0_id": exchange.tickets[0].ticket_id,
        "io_hint_req_0_full": exchange.tickets[0].ticket_full,
        "io_hint_req_1_id": exchange.tickets[1].ticket_id,
        "io_hint_req_1_full": exchange.tickets[1].ticket_full,
        "io_hint_req_2_id": exchange.tickets[2].ticket_id,
        "io_hint_req_2_full": exchange.tickets[2].ticket_full,
        "io_refill": exchange.result.refill,
        "io_hint_resp_valid": exchange.result.hint_resp_valid,
        "io_hint_resp_bits_id": exchange.result.response_id,
        "io_hint_resp_bits_replay_all": exchange.result.replay_all,
        "io_getGpa": exchange.result.get_gpa,
        "io_fromHwPrefetch": exchange.result.from_hw_prefetch,
        "io_fastHint_valid": exchange.notice.valid,
        "io_fastHint_bits_id": exchange.notice.notice_id,
    }


def compare_outputs(
    ut_check,
    matrix_id,
    expected,
    actual,
    *,
    fields=None,
    skip_tickets=False,
    note=None,
):
    keys = list(OUTPUT_KEYS) if fields is None else list(fields)
    filtered = []
    for key in keys:
        if skip_tickets and key.startswith("io_hint_req_"):
            continue
        if key in ("io_ptw_req_0_bits_vpn", "io_ptw_req_0_bits_s2xlate"):
            if expected["io_ptw_req_0_valid"] != 1:
                continue
        if key in (
            "io_hint_resp_bits_id",
            "io_hint_resp_bits_replay_all",
            "io_getGpa",
            "io_fromHwPrefetch",
        ):
            if expected["io_hint_resp_valid"] != 1:
                continue
        if key == "io_fastHint_bits_id":
            if expected["io_fastHint_valid"] != 1:
                continue
        filtered.append(key)
    if not filtered:
        return
    ut_check(
        matrix_id,
        expected={key: expected[key] for key in filtered},
        actual={key: actual[key] for key in filtered},
    )
