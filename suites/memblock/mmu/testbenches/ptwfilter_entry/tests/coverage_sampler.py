"""Functional-coverage sampling adapter for the real-DUT scenario tests.

The formal cover groups defined in ``ut_project/coverage.py`` are sampled from
the same Monitor-captured transaction exchanges and independent RefModel
diagnostics that feed the ``ut_check`` comparisons.  A single shared
``CoverageModel`` accumulates samples across functional test cases in one
runner session; selftest cases never sample the formal groups.
"""

from suites.memblock.mmu.testbenches.ptwfilter_entry.coverage import build_coverage

SHARED_COVERAGE = build_coverage()


def _occupancy(slots):
    occupied = [index for index, slot in enumerate(slots) if slot is not None]
    if not occupied:
        return "empty", occupied
    sent = [index for index in occupied if slots[index]["sent"]]
    if len(sent) == len(occupied):
        return "sent_only", occupied
    if not sent:
        return "unsent_only", occupied
    return "sent_and_unsent", occupied


class CoverageTracker:
    """Per-Harness tracker that samples the shared formal coverage model."""

    def __init__(self, model=None):
        self.model = model if model is not None else SHARED_COVERAGE
        self.ever_used = set()
        self.prev_context = None
        self.prev_cand = None
        self.wait_counter = 0
        self.prev_released_unsent = set()
        self.prev_reply_sig = None
        self.prev_reply_hit = None
        self.prev_reply_context = None
        self.last_valid_early = False
        self.pending_early = None
        self.after_cancel = False
        self.first_edge_after_cancel = False
        self.sampled_cycles = set()
        self.observations_by_cycle = {}

    def on_reset(self):
        """Drop cross-cycle history when the test explicitly resets the API."""
        self.prev_context = None
        self.prev_cand = None
        self.wait_counter = 0
        self.prev_released_unsent = set()
        self.prev_reply_sig = None
        self.prev_reply_hit = None
        self.prev_reply_context = None
        self.last_valid_early = False
        self.pending_early = None
        self.after_cancel = False
        self.first_edge_after_cancel = False

    def _build_alloc(self, exchange, diag, observations):
        if exchange.reset or exchange.flush:
            return
        ingress_offers = [offer for offer in exchange.offers if offer.kind == "ingress"]
        for offer in ingress_offers:
            lane = offer.fields["lane"]
            ld = diag["lanes"][lane]
            outcome = ld["outcome"]
            slot = ld["idx"] if outcome in ("new_alloc", "dup_existing", "dup_same_cycle") else None
            reused = 1 if slot is not None and slot in self.ever_used else 0
            if outcome == "dup_existing" and ld["existing"] is not None:
                stored = diag["eff_slots"][ld["existing"]]
                diff = 1 if (
                    ld["get_gpa"] != stored["get_gpa"]
                    or ld["from_hw_prefetch"] != stored["from_hw_prefetch"]
                ) else 0
            elif outcome == "dup_same_cycle" and ld["duplicate_of"] is not None:
                earlier = diag["lane_inputs"][ld["duplicate_of"]]
                diff = 1 if (
                    ld["get_gpa"] != earlier["get_gpa"]
                    or ld["from_hw_prefetch"] != earlier["from_hw_prefetch"]
                ) else 0
            else:
                diff = 0
            observations.append(("alloc", {
                "outcome": outcome,
                "lane": lane,
                "s2xlate": ld["s2xlate"],
                "getGpa": ld["get_gpa"],
                "fromHwPrefetch": ld["from_hw_prefetch"],
                "group_full": 1 if ld["group_full"] else 0,
                "slot_reuse": reused,
                "dup_attr_diff": diff,
            }))
        for ld in diag["lanes"]:
            if ld["outcome"] == "new_alloc":
                self.ever_used.add(ld["idx"])

    def _build_send(self, exchange, diag, observations):
        eff_slots = diag["eff_slots"]
        occ_state, _ = _occupancy(eff_slots)
        issue = exchange.issue
        if issue.valid == 0:
            state = "empty" if occ_state == "empty" else "all_sent"
        else:
            state = "pending_accept" if issue.accepted else "pending_wait"

        if issue.valid == 0:
            streak = "zero"
            wait_counter = 0
        elif not issue.ready:
            wait_counter = min(self.wait_counter + 1, 2)
            streak = "one" if wait_counter == 1 else "two_plus"
        else:
            streak = "two_plus" if self.wait_counter >= 2 else (
                "one" if self.wait_counter == 1 else "zero"
            )
            wait_counter = 0
        self.wait_counter = wait_counter

        reply_offer = next((offer for offer in exchange.offers if offer.kind == "reply"), None)
        resp_match = bool(reply_offer is not None and (
            any(diag["entry_match"]) or any(diag["cand_match"])
        ))
        released_unsent = {
            index for index in range(16)
            if reply_offer is not None
            and diag["entry_match"][index]
            and eff_slots[index] is not None
            and eff_slots[index]["sent"] == 0
        }
        unsent_release = "yes" if released_unsent else "no"
        same_cycle_alloc = "yes" if (
            not exchange.reset
            and not exchange.flush
            and any(ld["outcome"] == "new_alloc" for ld in diag["lanes"])
        ) else "no"

        context_changed = (
            self.prev_context is not None and exchange.context != self.prev_context
        )
        context_switch = "yes" if context_changed else "no"

        curr_cand = diag["issue_idx"] if diag["issue_valid"] else None
        if curr_cand == self.prev_cand:
            reselect = "context_change" if context_changed else "no_change"
        elif self.prev_cand is None:
            reselect = "context_change" if context_changed else "no_change"
        elif curr_cand is not None and curr_cand < self.prev_cand:
            reselect = "low_insert"
        elif self.prev_cand in self.prev_released_unsent:
            reselect = "release_unsent"
        else:
            reselect = "no_change"

        observations.append(("send", {
            "state": state,
            "wait_streak": streak,
            "reselect": reselect,
            "backpressure": "ready_low" if exchange.issue_ready == 0 else "ready_high",
            "accept": "accepted" if issue.accepted else "not_accepted",
            "resp_same_cycle": "yes" if resp_match else "no",
            "unsent_release": unsent_release,
            "same_cycle_alloc": same_cycle_alloc,
            "context_switch": context_switch,
        }))

        self.prev_context = exchange.context
        self.prev_cand = curr_cand
        self.prev_released_unsent = released_unsent

    def _build_hit(self, exchange, diag, observations):
        reply_offer = next((offer for offer in exchange.offers if offer.kind == "reply"), None)
        if reply_offer is None:
            return
        rf = reply_offer.fields
        resp_valid = rf["valid"]
        mode = rf["s2xlate"]
        if mode in (0, 1):
            level = rf["s1_entry_level"]
            n_flag = rf["s1_entry_n"]
            eff_vpn = (rf["s1_entry_tag"] << 3) | rf["s1_addr_low"]
        elif mode == 2:
            level = rf["s2_entry_level"]
            n_flag = rf["s2_entry_n"]
            eff_vpn = rf["s2_entry_tag"]
        else:
            level = min(rf["s1_entry_level"], rf["s2_entry_level"])
            n_flag = 1 if (
                (rf["s1_entry_n"] and rf["s2_entry_level"] != 0)
                or (rf["s2_entry_n"] and rf["s1_entry_level"] != 0)
                or (rf["s1_entry_n"] and rf["s2_entry_n"])
            ) else 0
            eff_vpn = (rf["s1_entry_tag"] << 3) | rf["s1_addr_low"]
        valididx_bit = (rf["valididx"] >> rf["s1_addr_low"]) & 1

        eff_slots = diag["eff_slots"]
        hits = diag["hits"] if resp_valid == 1 else []
        current_hit = 1 if exchange.result.hint_resp_valid == 1 else 0
        sig = tuple(sorted(rf.items()))
        context = (
            exchange.context.satp_asid,
            exchange.context.vsatp_asid,
            exchange.context.hgatp_vmid,
        )
        if (
            self.prev_reply_sig == sig
            and self.prev_reply_context is not None
            and self.prev_reply_context != context
            and self.prev_reply_hit != current_hit
        ):
            context_switch = "switched"
        else:
            context_switch = "stable"
        self.prev_reply_sig = sig
        self.prev_reply_context = context
        self.prev_reply_hit = current_hit

        if hits:
            sent_flags = [
                eff_slots[index]["sent"] for index in hits if eff_slots[index] is not None
            ]
            if sent_flags and all(sent_flags):
                sent_state = "sent"
            elif sent_flags and not any(sent_flags):
                sent_state = "unsent"
            else:
                sent_state = "mixed"
        else:
            occ_state, _ = _occupancy(eff_slots)
            sent_state = {
                "sent_only": "sent",
                "unsent_only": "unsent",
                "sent_and_unsent": "mixed",
                "empty": "none",
            }[occ_state]

        candidate_only = "yes" if (
            resp_valid == 1 and not hits and any(diag["cand_match"])
        ) else "no"
        if resp_valid == 0:
            outcome = "invalid_resp"
        elif hits:
            outcome = "hit"
        elif any(diag["cand_match"]):
            outcome = "candidate_only"
        elif any(
            slot is not None
            and slot["vpn"] == eff_vpn
            and slot["s2xlate"] != mode
            for slot in eff_slots
        ):
            outcome = "mode_mismatch"
        else:
            outcome = "nomatch"

        if not hits:
            hit_count = "zero"
        elif len(hits) == 1:
            hit_count = "one"
        else:
            hit_count = "multi"

        observations.append(("hit", {
            "hit_count": hit_count,
            "mode": mode,
            "level": level,
            "n_flag": n_flag,
            "perm_g": rf["s1_entry_perm_g"],
            "valididx": valididx_bit,
            "context_switch": context_switch,
            "sent_state": sent_state,
            "candidate_only": candidate_only,
            "flush_same_cycle": "yes" if exchange.flush == 1 else "no",
            "resp_valid": resp_valid,
            "outcome": outcome,
        }))

    def _build_fast(self, exchange, diag, observations):
        pending = self.pending_early
        if pending is not None:
            notice_valid = 1 if exchange.notice.valid == 1 else 0
            if pending["sample_flush"]:
                shield = "flush_sample"
            elif exchange.reset == 1:
                shield = "reset_between"
            elif exchange.flush == 1:
                shield = "flush_output"
            else:
                shield = "none"
            observations.append(("fast", {
                "match": pending["match"],
                "mode": pending["mode"],
                "notice_valid": notice_valid,
                "shield": shield,
                "consecutive": pending["consecutive"],
                "hit_state": pending["hit_state"],
                "release_same_cycle": pending["release_same_cycle"],
                "alloc_same_cycle": pending["alloc_same_cycle"],
                "multi_hit_diag": pending["multi_hit_diag"],
            }))

        early_in = diag["early_in"]
        evalid = early_in["valid"] == 1
        mode = early_in["s2xlate"]
        eff_slots = diag["eff_slots"]
        if not evalid:
            match = "no_early"
            hit_state = "unsent"
            release = "no"
            alloc = "no"
            multi_hit = 0
        else:
            fast_vpn = (
                early_in["s2_entry_tag"]
                if mode == 2
                else ((early_in["s1_entry_tag"] << 3) | early_in["s1_addr_low"])
            )
            matched = [
                index for index, slot in enumerate(eff_slots)
                if slot is not None
                and slot["s2xlate"] == mode
                and slot["vpn"] == fast_vpn
            ]
            if matched:
                match = "exact_hit"
                hit_state = "sent" if eff_slots[matched[0]]["sent"] else "unsent"
                release = "yes" if any(
                    diag["entry_match"][index] for index in matched
                ) else "no"
            else:
                mode_mismatch = any(
                    slot is not None
                    and slot["vpn"] == fast_vpn
                    and slot["s2xlate"] != mode
                    for slot in eff_slots
                )
                match = "mode_mismatch" if mode_mismatch else "diff_one_bit"
                hit_state = "unsent"
                release = "yes" if any(
                    diag["entry_match"][index] and eff_slots[index] is not None
                    for index in range(16)
                ) else "no"
            alloc = "yes" if (
                not exchange.reset
                and not exchange.flush
                and any(ld["outcome"] == "new_alloc" for ld in diag["lanes"])
            ) else "no"
            multi_hit = 1 if len(matched) >= 2 else 0

        consecutive = "yes" if (self.last_valid_early and evalid) else "no"
        self.pending_early = {
            "match": match,
            "mode": mode,
            "hit_state": hit_state,
            "release_same_cycle": release,
            "alloc_same_cycle": alloc,
            "consecutive": consecutive,
            "sample_flush": exchange.flush == 1,
            "multi_hit_diag": multi_hit,
        }
        self.last_valid_early = evalid

    def _build_clear(self, exchange, diag, observations):
        raw_slots = diag["raw_slots"]
        eff_slots = diag["eff_slots"]
        event = None
        if exchange.reset == 1:
            event = "async_reset"
        elif exchange.flush == 1:
            event = "flush_race"
        else:
            occ_state, _ = _occupancy(eff_slots)
            new_alloc = any(ld["outcome"] == "new_alloc" for ld in diag["lanes"])
            if self.after_cancel and occ_state == "empty" and new_alloc:
                event = "reuse"

        if event is not None:
            if event == "reuse":
                occupancy = "empty"
                occupancy_detail = "empty"
                reuse_first_edge = "yes" if self.first_edge_after_cancel else "no"
            else:
                occupancy_detail, _ = _occupancy(raw_slots)
                occupancy = occupancy_detail
                reuse_first_edge = "no"
            issue = exchange.issue
            same_cycle_accept = "yes" if issue.accepted else "no"
            same_cycle_return = "yes" if exchange.result.hint_resp_valid == 1 else "no"
            same_cycle_alloc = "yes" if any(
                ld["outcome"] == "new_alloc" for ld in diag["lanes"]
            ) else "no"
            notice_shield = "yes" if (
                exchange.flush == 1
                and diag["raw_fast_valid"]
                and diag["raw_fast_mask"] != 0
            ) else "no"
            reset_and_flush = "yes" if (
                exchange.reset == 1 and exchange.flush == 1
            ) else "no"
            observations.append(("clear", {
                "event": event,
                "occupancy": occupancy,
                "same_cycle_accept": same_cycle_accept,
                "same_cycle_return": same_cycle_return,
                "same_cycle_alloc": same_cycle_alloc,
                "notice_shield": notice_shield,
                "reuse_first_edge": reuse_first_edge,
                "reset_and_flush": reset_and_flush,
            }))

        if exchange.reset == 1 or exchange.flush == 1:
            self.after_cancel = True
            self.first_edge_after_cancel = True
        elif event == "reuse":
            self.after_cancel = False
            self.first_edge_after_cancel = False
        elif self.first_edge_after_cancel:
            self.first_edge_after_cancel = False

    def process_cycle(self, exchange, diag):
        observations = []
        self._build_alloc(exchange, diag, observations)
        self._build_send(exchange, diag, observations)
        self._build_hit(exchange, diag, observations)
        self._build_fast(exchange, diag, observations)
        self._build_clear(exchange, diag, observations)
        self.observations_by_cycle[exchange.cycle] = observations

    def sample_cycle(self, cycle):
        if cycle in self.sampled_cycles:
            return
        self.sampled_cycles.add(cycle)
        for group, observation in self.observations_by_cycle.get(cycle, ()):
            getattr(self.model, f"sample_{group}")(observation)
