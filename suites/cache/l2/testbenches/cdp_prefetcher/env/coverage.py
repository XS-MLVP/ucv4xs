"""Project checked native edges onto the registered functional bins."""

from collections import deque

from ..coverage import CDPCoverage
from ..transactions import RESP_FIELDS


# Each point is enabled only in scenarios that check its observation and
# completion. In particular, setup traffic in other cases earns no hits.
_POINTS = {
    "DETECT-GATE": "lane detect_gate detect_consumption",
    "DETECT-CAPACITY": "lane detect_capacity_outcome detect_consumption",
    "TRAIN-FIFO": "training_queue_outcome both_training_enqueues",
    "TRAIN-FULL": "training_queue_outcome",
    "DEGREE-CAPACITY": "slot_candidate degree_capacity_outcome degree_branch",
    "DEGREE-ARB": "slot_candidate degree_arbitration degree_branch",
    "VPN-CONFLICT": "training_conflict training_proposal table_update",
    "VPN-REFRESH": "table_update stable_lookup",
    "FILTER-TRAIN": "training_access count_update",
    "FILTER-QUERY-OWNER": "query_accept query_consume query_block_and_return",
    "FILTER-QUERY-WRITE": "query_accept query_consume query_block_and_return functional_access",
    "FILTER-QUERY-SWEEP": "query_accept query_consume query_block_and_return functional_recovery",
    "SEND-ALLOC": "allocation",
    "TLB-REQUEST": "request_accept",
    "TLB-RETRY": "request_accept retry_progress",
    "TLB-MAP": "request_accept response_and_effect translation_identity",
    "TLB-PROTECT": "request_accept response_and_effect pmp_phase_change",
    "L2-FILTER": "result_handshake",
    "L2-STALL": "result_handshake",
    "SRAM-ACCESS": "mbist_write mbist_readback_bank mbist_readback_row",
    "SRAM-MASK": "mbist_write mbist_readback_bank mbist_readback_row mbist_address_selection",
    "SRAM-SELECT-HOLD": "mbist_write functional_access",
    "RESET-LOCAL": "local_clear",
    "RESET-SWEEP": "sweep_control_row sweep_zero_write_row sweep_exit",
    "RESET-READ-RESUME": "functional_recovery",
}


def _mask(row, *fields):
    return sum(bool(row[field]) << index for index, field in enumerate(fields))


def _actual_write(port):
    return port["mask"] if port["en"] and port["write"] else 0


def _delta(post, pre, field, modulus=16):
    return (post[field] - pre[field]) % modulus


class NativeCoverage:
    """Consume the monitor snapshot after the on-edge checker has compared it."""

    def __init__(self, scenarios, *, capture):
        self.scenarios = {name.removeprefix("SC-CDP-") for name in scenarios}
        self.points = {point for name in self.scenarios for point in _POINTS.get(name, "").split()}
        self.coverage = CDPCoverage(capture=capture and bool(self.points), defer=bool(self.points))
        if not self.points:
            self.points = {"request_accept"}  # local environment diagnostics only
        self.coverage.allowed_points = self.points
        self._reset()
        self._local_live = None

    def _reset(self):
        self.coverage.reset_history()
        self._detect = [deque() for _ in range(4)]
        self._degree = [deque() for _ in range(4)]
        self._degree_slots = {}
        self._source = {}
        self._send_slots = set()
        self._attempts = {}
        self._responses = {}
        self._mapped = []
        self._read = {}
        self._query_row = None
        self._train_offers = deque()
        self._train_sequence = 0
        self._next_train = None
        self._filter_result = None
        self._send_count = {}
        self._vpn_recent = None

    def observe(self, sample, events, levels):
        if not self.points:
            return
        pre, post = sample.internal_before or {}, sample.internal_after or {}
        if sample.before.reset:
            if events.reset_asserted:
                self._reset()
                if "RESET-LOCAL" in self.scenarios:
                    keys = [f"entry{i}" for i in range(16)] + [f"detect{i}" for i in range(4)]
                    if all(key in pre and key in post for key in keys):
                        self.coverage.reset_clear_edge(
                            reset=True, valid_before=self._local_live if self._local_live is not None
                            else any(pre[key]["valid"] for key in keys),
                            valid_after=int(any(post[key]["valid"] for key in keys)),
                        )
            self._local_live = None
            return

        if "RESET-LOCAL" in self.scenarios:
            self._local_live = any(row["valid"] for name, row in post.items()
                                   if name.startswith(("entry", "detect")))
        offered = dict(sample.before.offered)
        if "lane" in self.points or "slot_candidate" in self.points:
            self._detection(sample, pre, post, offered)
        if "training_queue_outcome" in self.points:
            histories = []
            for branch in ("vpn", "filter"):
                queue = pre[branch]
                used = (queue["tail"] - queue["head"]) % 8
                histories.append((branch in offered, used or 8 * queue["maybe_full"],
                                  bool(queue["write"]), bool(queue["take"])))
            self.coverage.training_ingress_edge(vpn=histories[0], filtering=histories[1])
        if "table_update" in self.points:
            self._vpn(sample.edge, pre, post)
        if "request_accept" in self.points or "allocation" in self.points:
            self._translation(sample, events, pre, post)
        if "query" in pre and (self.points & {
                "query_accept", "functional_access", "functional_recovery",
                "training_access", "result_handshake"}):
            self._filter(sample, pre, post, levels)
        if "sweep" in pre and self.points & {"sweep_exit", "functional_recovery"}:
            self._sweep(pre, post, levels)
        if self.points & {"mbist_write", "mbist_readback_row"}:
            self._mbist(sample, events, pre, levels)

    def _detection(self, sample, pre, post, offered):
        origin = self._source.pop(sample.edge - 3, None)
        for lane, queue in enumerate(self._detect):
            name = f"detect{lane}"
            prev, after = pre[name], post[name]
            used = (prev["tail"] - prev["head"]) % 16
            popped = bool(prev["valid"] and prev["ready"])
            identity = queue.popleft() if popped else None
            if identity is not None and "slot_candidate" in self.points:
                self._source[sample.edge] = identity
            commit = _delta(after, prev, "tail")
            if commit:
                queue.extend((sample.edge, lane, half) for half in range(commit))
            if "lane" in self.points:
                valid = name in offered
                writes = _mask(prev, "write0", "write1")
                # Gate probes run with room for both halves. With a full
                # queue, absence of a write tells us nothing about eligibility.
                eligible = bool(writes) if used <= 6 and valid else None
                if writes:
                    eligible = True
                if used >= 7 and "DETECT-CAPACITY" in self.scenarios and valid:
                    # This scenario compares every pulse against the enabled
                    # cold-miss producer control, including correctly rejected
                    # full attempts. Use the sampled tuple to select it.
                    _, depth, _, hit = offered[name]
                    eligible = not hit and depth == 0
                self.coverage.detect_ingress_edge(
                    lane=lane, offered=valid, enabled=sample.before.enable,
                    eligible=eligible, free_before=8-used, write_mask=writes,
                    committed=commit, popped=popped, popped_half=identity[2] if identity else None,
                    used_after=(after["tail"] - after["head"]) % 16,
                )
        if "slot_candidate" not in self.points:
            return

        valid_mask = take_mask = 0
        grant = None
        for lane, queue in enumerate(self._degree):
            name = f"degree{lane}"
            prev, after = pre[name], post[name]
            valid = bool(prev["valid"])
            take = bool(valid and prev["ready"])
            valid_mask |= valid << lane
            take_mask |= take << lane
            if take:
                branch, committed, old_slot = queue.popleft()
                grant = lane, branch, committed, old_slot
            slot = pre[f"slot{lane}"]
            self.coverage.detect_slot_edge(
                slot=lane, half_identity=origin, s3_candidate_valid=bool(slot["candidate"]),
            )
            commit = _delta(after, prev, "tail")
            self.coverage.degree_queue_edge(
                candidate_valid=bool(slot["candidate"]),
                free_before=8 - (prev["tail"] - prev["head"]) % 16,
                write_mask=_mask(prev, "write0", "write1", "write2"),
                committed=commit, dequeued=take,
            )
            for branch in range(commit):
                key = lane, (prev["tail"] + branch) % 8
                identity = sample.edge, lane, branch
                queue.append((branch, identity, self._degree_slots.get(key)))
                self._degree_slots[key] = identity
        winner, branch, identity, prior = grant or (None, None, None, None)
        self.coverage.degree_arb_edge(
            valid_mask=valid_mask, dequeue_mask=take_mask, send_valid=bool(pre["send"]["valid"]),
            winner=winner, branch=branch, committed_identity=identity, prior_slot_identity=prior,
        )

    def _vpn(self, edge, pre, post):
        pipe, table, fifo = pre["vpn_pipe"], pre["vpn_table"], pre["vpn"]
        refresh = table["count"] != 0 and post["vpn_table"]["count"] == 0
        self.coverage.vpn_table_edge(
            train_proposed=bool(table["proposal"]), ordinary_write=bool(table["write"]),
            refresh_write=refresh,
        )
        if "stable_lookup" in self.points:
            for port in range(5):
                valid = pre[f"slot{port}"]["s1"] if port < 4 else pipe["valid1"]
                if valid:
                    row = pre[f"vpn_lookup{port}"]
                    self.coverage.vpn_lookup_settled(
                        port=port, consumer_identity=(edge, port),
                        main_word=tuple(row[f"tag{way}"] for way in range(4)),
                        sub_word=tuple(row[f"valid{way}"] for way in range(4)),
                    )
        if "training_conflict" not in self.points:
            return
        head = (pipe["head_main"], pipe["head_tag"]) if fifo["maybe_full"] or fifo["head"] != fifo["tail"] else None
        keys = tuple((pipe[f"main{i}"], pipe[f"tag{i}"]) for i in range(1, 5) if pipe[f"valid{i}"])
        self.coverage.vpn_training_edge(
            head_key=head, inflight_keys=keys, dequeued=bool(fifo["take"]),
            recent_key=self._vpn_recent, proposal_valid=bool(table["proposal"]),
            matched_main=not table["alloc_main"], matched_sub=not (table["alloc_main"] or table["alloc_sub"]),
        )
        if pipe["valid4"]:
            self._vpn_recent = pipe["main4"], pipe["tag4"]

    def _translation(self, sample, events, pre, post):
        entries = {i: pre[f"entry{i}"] for i in range(16) if f"entry{i}" in pre}
        after = {i: post[f"entry{i}"] for i in entries}
        live = {i: row["vline"] for i, row in entries.items() if row["valid"]}
        read = sample.before
        if "allocation" in self.points and pre["send"]["valid"]:
            offered = pre["send"]["address"] // 64
            added = [i for i, row in after.items() if i not in live and row["valid"] and row["vline"] == offered]
            released = [i for i in live if not after[i]["valid"]]
            self.coverage.send_allocation_edge(
                offered_line=offered, live_lines=live, allocated_slots=added,
                released_slots=released, reused_slot=any(i in self._send_slots for i in added),
            )
            self._send_slots.update(added)

        if events.tlb_offer is not None:
            address = read.tlb_request.vaddr
            candidates = [row for row in entries.values() if row["valid"] and row["vline"] // 64 == address // 4096]
            retry = bool(candidates and all(row["retry"] for row in candidates))
            stage = post.get("tlb_stage")
            reloaded = bool(stage["tlb_s1_valid"]) if stage is not None else None
            self.coverage.tlb_request_edge(
                valid=True, ready=read.tlb_ready, stall_edges=events.tlb_stall_edges,
                reloaded=reloaded, retry_armed=retry, offer_identity=events.tlb_offer,
            )
            if sample.tlb_fire and candidates:
                self._attempts[events.tlb_offer] = address, retry

        if "retry_progress" in self.points:
            for i, row in entries.items():
                eligibility = pre.get(f"eligible{i}", {}).get("valid")
                self.coverage.tlb_retry_timer_edge(
                    identity=(i, row["vline"]) if row["valid"] else None,
                    retry_enabled=bool(row["retry"]), timer=row["timer"],
                    eligible=bool(eligibility) if eligibility is not None else None,
                )

        payload = dict(zip(RESP_FIELDS, read.tlb_response or ()))
        identity = events.response_identity
        if identity in self._attempts:
            attempt = self._attempts.pop(identity)
            if payload["miss"]:
                self._translation_effect(identity, attempt, payload, read.pmp, None, entries, after)
            else:
                self._responses[identity] = attempt, payload, read.pmp
        identity = events.pmp_identity
        if identity in self._responses:
            attempt, payload, prior = self._responses.pop(identity)
            self._translation_effect(identity, attempt, payload, read.pmp, prior, entries, after)

    def _translation_effect(self, identity, attempt, payload, pmp, prior, entries, after):
        address, retry = attempt
        target = {i: row for i, row in entries.items() if row["valid"] and row["vline"] // 64 == address // 4096}
        if not target or not self.points & {"retry_progress", "response_and_effect"}:
            return
        released = all(not after[i]["valid"] for i in target)
        translated = all(after[i]["valid"] and after[i]["physical_valid"] and
                         after[i]["vline"] == row["vline"] and not row["physical_valid"]
                         for i, row in target.items())
        retry_after = all(after[i]["valid"] and after[i]["retry"] and after[i]["timer"] == 0 for i in target)
        self.coverage.tlb_response_effect(
            accepted_attempt=(identity, retry), response_valid=True, miss=bool(payload["miss"]),
            flags=tuple(bool(payload[key]) for key in ("gpf", "pf", "af")), pbmt=payload["pbmt"],
            pmp=(bool(pmp.ld), bool(pmp.mmio)),
            prior_pmp=(bool(prior.ld), bool(prior.mmio)) if prior is not None else None,
            translated=translated, released=released, retry_enabled_after=retry_after,
        )
        if translated and "translation_identity" in self.points:
            for i, row in target.items():
                record = ((identity, i), row["vline"], after[i]["pline"])
                for previous in self._mapped:
                    self.coverage.tlb_translated_pair(first=previous, second=record)
                self._mapped.append(record)

    def _mbist(self, sample, events, pre, levels):
        for identity in events.mbist_reads:
            bank = int(identity.channel[-1])
            receipt = self._read.pop(bank, None)
            if receipt is None:
                continue
            edge, address = receipt
            self.coverage.sram_readback_settled(
                bank=bank, read_edge=edge, edge=sample.edge, address=address, mbist=True,
                data=sample.mbist_readback[bank],
            )
        offered = dict(sample.before.offered)
        for bank in range(3):
            channel = f"mbist{bank}"
            port = pre.get(f"bank{bank}")
            if channel not in offered or port is None:
                continue
            re, we, addr_rd, _, mask = offered[channel]
            addr = levels[channel, "addr"]
            ack = bool(levels[channel, "ack"])
            hold = bool(levels[f"sram{bank}", "ram_hold"])
            if re and port["en"] and not port["write"] and port["row"] == addr_rd:
                self._read[bank] = sample.edge, port["row"]
            if we and (not _actual_write(port) or port["row"] == addr_rd):
                self.coverage.sram_mbist_write_edge(
                    bank=bank, ack=ack, write_enable=True, selected=bool(levels[channel, "selected"]),
                    hold=hold, requested_mask=mask, actual_mask=_actual_write(port),
                    actual_addr=port["row"], addr=addr, addr_rd=addr_rd,
                    sweeping=bool(pre["sweep"]["active"]),
                )

    def _filter(self, sample, pre, post, levels):
        q, table, route = (pre[group] for group in ("query", "table", "route"))
        train, send = (pre[group] for group in ("filter_pipe", "send"))
        sweep = bool(pre["sweep"]["active"])
        valids = tuple(bool(q[f"{owner}_valid"]) for owner in ("train", "send"))
        readies = tuple(bool(q[f"{owner}_ready"]) for owner in ("train", "send"))
        train_identity = self._train_sequence if valids[0] and self._train_offers else None
        bank_ready = tuple(bool(pre[f"bank{i}_read"]["ready"]) for i in range(3))
        self.coverage.filter_query_edge(
            edge=sample.edge, valids=valids, readies=readies,
            shared_valid=bool(q["valid"]), shared_ready=bool(q["ready"]), group_index=q["group"],
            response_valid=bool(table["response"]), consumption_mask=int(bool(train["consume"])) + 2 * int(bool(send["consume"])),
            routed_owner=route["owner"], train_write_valid=bool(table["train_proposal"]),
            sweep_active=sweep, bank_readies=bank_ready, train_identity=train_identity,
        )
        bank_ports = tuple(pre[f"bank{i}"] for i in range(3))
        bank_post = tuple(post[f"bank{i}"] for i in range(3))
        if "functional_access" in self.points:
            for i, port in enumerate(bank_ports):
                self.coverage.sram_functional_edge(
                    ack=bool(levels[f"mbist{i}", "ack"]), sweeping=sweep,
                    read_valid=bool(pre[f"bank{i}_read"]["valid"])
                    or (q["valid"] and not bank_ready[i] and bool(_actual_write(port))),
                    read_ready=bank_ready[i], write_valid=bool(table["train_proposal"]),
                    write_mask=_actual_write(port),
                )
                if table["response"] and (train["consume"] or send["consume"]) and self._query_row is not None:
                    edge, row = self._query_row
                    self.coverage.sram_readback_settled(
                        bank=i, read_edge=edge, edge=sample.edge, address=row,
                        mbist=False, data=sample.mbist_readback[i],
                    )

        if "training_access" in self.points:
            task = self._filter_result
            if task is not None:
                evict, used, hit, count = task
                self.coverage.filter_training_edge(
                    task_valid=True, evict=evict, hit=hit, used=used, count_before=count,
                    train_fire=bool(table["train_write"]),
                    bank_write_mask=sum(bool(_actual_write(port)) << i for i, port in enumerate(bank_ports)),
                )
            self._filter_result = None
            if train["consume"]:
                tag, offset = train["consume_tag"], train["consume_offset"]
                hit, count = self._read_count(bank_post, tag, offset)
                if self._next_train is not None:
                    self._filter_result = (*self._next_train, hit, count)

        if "result_handshake" in self.points and "entry0" in pre:
            slot = send["result_slot"]
            entry = pre[f"entry{slot}"]
            ready = sample.before.l2_ready
            identity = (slot, entry["vline"]) if entry["valid"] else None
            if send["result"]:
                hit, value = self._send_count.pop(slot, (None, None))
                retired = bool(send["release"] and not post[f"entry{slot}"]["valid"])
                self.coverage.l2_result_edge(
                    identity=identity, result_valid=True, filter_hit=hit, count=value,
                    valid=sample.before.l2_request is not None, ready=ready, released=retired,
                )
            if send["consume"]:
                slot = send["query_slot"]
                entry = pre[f"entry{slot}"]
                if entry["valid"] and entry["physical_valid"]:
                    line = entry["pline"]
                    self._send_count[slot] = self._read_count(bank_post, line >> 18, (line >> 6) % 64)
                    self.coverage.l2_result_edge(
                        identity=None, result_valid=False, filter_hit=None, count=None,
                        valid=None, ready=None, released=None, recontending_identity=(slot, entry["vline"]),
                    )

        if valids[0] and readies[0]:
            self._next_train = self._train_offers.popleft() if self._train_offers else None
            self._train_sequence += 1
        if pre["filter"]["take"]:
            self._train_offers.append((bool(pre["filter"]["filter_evict"]), bool(pre["filter"]["filter_hit"])))
        self._query_row = (sample.edge, q["group"]) if q["valid"] and q["ready"] else None

    @staticmethod
    def _read_count(ports, tag, offset):
        meta = ports[0]["readback"]
        ways = [way for way in range(4) if (meta >> (25 * way)) & ((1 << 25) - 1) == (1 << 24) | tag]
        if len(ways) != 1:
            return (False, None) if not ways else (None, None)
        count = ports[1 + offset // 32]["readback"] >> (64 * ways[0] + 2 * (offset % 32))
        return True, count % 4

    def _sweep(self, pre, post, levels):
        sweep, port = pre["sweep"], pre["bank0"]
        query = pre.get("query", {})
        self.coverage.sram_sweep_edge(
            active=bool(sweep["active"]), active_after=bool(post["sweep"]["active"]), row=sweep["row"],
            ack=bool(levels["mbist0", "ack"]), hold=bool(levels["sram0", "ram_hold"]),
            array_write_mask=_actual_write(port), actual_addr=port["row"], actual_data=port["data"],
            train_query_valid=bool(query.get("train_valid")), shared_ready=bool(query.get("ready")),
            query_group=query.get("group"),
            train_identity=self._train_sequence if query.get("train_valid") and self._train_offers else None,
        )
