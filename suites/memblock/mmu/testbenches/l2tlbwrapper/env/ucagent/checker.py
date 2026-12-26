"""Cycle snapshots and the independent ledger for L2TLBWrapper.

The ledger is built only from the specification's protocol rules
(``L2TLBWrapper/component_spec.md`` P-QUERY/P-MEM/P-QUIET/P-OBS): it observes
pre-edge snapshots of every channel, reconstructs the 6-bit translation count
and 16-bit wait set, checks Q hold stability, A alignment, D beat sequencing and
the two-cycle wfi safe relation.  It never reads DUT internal state as an
expected value.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class CycleSnapshot:
    """Immutable per-cycle pre-edge snapshot of every channel."""

    cycle: int
    channels: Dict[str, Dict[str, Optional[int]]]
    widths: Dict[str, int]

    def ch(self, name: str) -> Dict[str, Optional[int]]:
        return self.channels[name]

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        channels = self.__dict__.get("channels", {})
        if name in channels:
            return channels[name]
        raise AttributeError(name)


@dataclass
class LedgerStatus:
    cycle: int
    count: int
    wait_bits: int
    accepted_q: int
    consumed_r: int
    offered_a: int
    completed_a: int
    violations: List[dict] = field(default_factory=list)
    finished: bool = False

    def settled(self) -> bool:
        return (
            self.count == 0
            and self.wait_bits == 0
            and not self.violations
            and self.finished
        )


class IndependentLedger:
    """Independent protocol ledger reconstructed from observed pre-edge snapshots."""

    def __init__(self):
        self.cycle = 0
        self.count = 0
        self.wait_bits = 0
        self.prev_q_hold = {0: None, 1: None}
        self.d_active = None
        self.since_reset = 0
        self.prev_perf = None
        self.wfi_req_history = []
        self.wait_pre_history = []
        self.violations = []
        self.q_accepted = []
        self.q_held = []
        self.a_accepted = []
        self.r0_events = []
        self.r1_events = []
        self.d_beats = []
        self.wfi_samples = []
        self.perf_changes = []
        self.flush_events = []
        self.accepted_q = 0
        self.consumed_r = 0
        self.offered_a = 0
        self.completed_a = 0
        self.count_pre = 0
        self.wait_pre = 0
        self.q_accepts_this_cycle = 0
        self.r_consumes_this_cycle = 0
        self.a_set_mask_this_cycle = 0
        self.d_clear_mask_this_cycle = 0
        self.flush_hist = []
        self.flush_this_cycle = False
        self.flush_sources_this_cycle = []
        self.wait_preserved_this_cycle = False

    def _violate(self, cycle, kind, detail):
        self.violations.append({"cycle": cycle, "kind": kind, "detail": detail})

    def reset_state(self):
        self.count = 0
        self.wait_bits = 0
        self.prev_q_hold = {0: None, 1: None}
        self.d_active = None
        self.flush_hist = []
        self.flush_this_cycle = False
        self.flush_sources_this_cycle = []
        self.wait_preserved_this_cycle = False

    def observe(self, snap: CycleSnapshot):
        """Consume one pre-edge snapshot and update all independent state."""
        self.cycle = snap.cycle
        reset = snap.ch("reset_in")["reset"]

        if reset:
            self.reset_state()
            self.since_reset = 0
            self.wfi_req_history = []
            self.wait_pre_history = []
            self.prev_perf = None
            self._observe_wfi(snap, history_ready=False)
            return

        self.since_reset += 1
        wait_pre = self.wait_bits
        self.count_pre = self.count
        self.wait_pre = wait_pre
        raw_flush_sources = []
        if snap.ch("f_in")["valid"]:
            raw_flush_sources.append("f_valid")
        cin = snap.ch("c_in")
        if cin["satp_changed"]:
            raw_flush_sources.append("satp_changed")
        if cin["vsatp_changed"]:
            raw_flush_sources.append("vsatp_changed")
        if cin["hgatp_changed"]:
            raw_flush_sources.append("hgatp_changed")
        if cin["priv_virtChanged"]:
            raw_flush_sources.append("virt_changed")
        effective_flush_sources = list(self.flush_hist[0]) if len(self.flush_hist) >= 2 else []
        self.flush_hist.append(raw_flush_sources)
        if len(self.flush_hist) > 2:
            self.flush_hist.pop(0)
        self.flush_this_cycle = bool(effective_flush_sources)
        self.flush_sources_this_cycle = effective_flush_sources
        self.wait_preserved_this_cycle = self.flush_this_cycle and wait_pre != 0
        q_accepts = 0
        r_consumes = 0
        a_set_mask = 0
        d_clear_mask = 0

        for ch in (0, 1):
            qin = snap.ch(f"q{ch}_in")
            qout = snap.ch(f"q{ch}_out")
            valid = qin["valid"]
            ready = qout["ready"]
            payload = (qin["vpn"], qin["s2xlate"])
            held_before = self.prev_q_hold[ch]
            if held_before is not None:
                if not valid or payload != held_before:
                    self._violate(
                        snap.cycle,
                        "Q_HOLD",
                        {
                            "channel": ch,
                            "previous": held_before,
                            "current_valid": valid,
                            "current": payload,
                        },
                    )
            if valid and ready:
                q_accepts += 1
                self.accepted_q += 1
                self.q_accepted.append(
                    {
                        "cycle": snap.cycle,
                        "channel": ch,
                        "vpn": qin["vpn"],
                        "s2xlate": qin["s2xlate"],
                    }
                )
                self.prev_q_hold[ch] = None
            elif valid and not ready:
                self.q_held.append(
                    {
                        "cycle": snap.cycle,
                        "channel": ch,
                        "vpn": qin["vpn"],
                        "s2xlate": qin["s2xlate"],
                    }
                )
                self.prev_q_hold[ch] = payload
            else:
                self.prev_q_hold[ch] = None

        aout = snap.ch("a_out")
        ain = snap.ch("a_in")
        a_valid = aout["valid"]
        if a_valid:
            self.offered_a += 1
            if (aout["address"] & 0x3F) != 0:
                self._violate(
                    snap.cycle,
                    "A_ALIGN",
                    {"address": aout["address"], "source": aout["source"]},
                )
        if a_valid and ain["ready"]:
            source = aout["source"]
            a_set_mask |= 1 << source
            self.a_accepted.append(
                {
                    "cycle": snap.cycle,
                    "source": source,
                    "address": aout["address"],
                }
            )

        d_clear_mask, d_events = self._observe_d(snap, wait_pre | a_set_mask)
        for event in d_events:
            self.d_beats.append(event)

        r0out = snap.ch("r0_out")
        r0in = snap.ch("r0_in")
        r0_valid = r0out["resp_valid"]
        r0_ready = r0in["resp_ready"]
        if r0_valid:
            consumed = bool(r0_valid and r0_ready)
            self.r0_events.append(
                {
                    "cycle": snap.cycle,
                    "valid": r0_valid,
                    "ready": r0_ready,
                    "consumed": consumed,
                    "payload": {k: v for k, v in r0out.items() if k != "resp_valid"},
                }
            )
            if consumed:
                r_consumes += 1
                self.consumed_r += 1

        r1out = snap.ch("r1_out")
        r1_valid = r1out["resp_valid"]
        if r1_valid:
            self.r1_events.append(
                {
                    "cycle": snap.cycle,
                    "payload": {k: v for k, v in r1out.items() if k != "resp_valid"},
                }
            )
            r_consumes += 1
            self.consumed_r += 1

        self.q_accepts_this_cycle = q_accepts
        self.r_consumes_this_cycle = r_consumes
        self.a_set_mask_this_cycle = a_set_mask
        self.d_clear_mask_this_cycle = d_clear_mask
        if self.flush_this_cycle:
            self.count = 0
            self.flush_events.append(
                {"cycle": snap.cycle, "sources": list(self.flush_sources_this_cycle)}
            )
        else:
            self.count = (self.count + q_accepts - r_consumes) & 0x3F
        self.wait_bits = (wait_pre | a_set_mask) & ~d_clear_mask & 0xFFFF
        if self.count > 40:
            self._violate(
                snap.cycle,
                "COUNT_RANGE",
                {"count": self.count, "q_accepts": q_accepts, "r_consumes": r_consumes},
            )

        self._observe_wfi(snap, history_ready=True, wait_pre=wait_pre)
        self._observe_perf(snap)
        self.wait_pre_history.append(wait_pre)
        if len(self.wait_pre_history) > 4:
            self.wait_pre_history.pop(0)
        self.wfi_req_history.append(snap.ch("w_in")["wfiReq"])
        if len(self.wfi_req_history) > 4:
            self.wfi_req_history.pop(0)

    def _observe_d(self, snap, outstanding_bits):
        d = snap.ch("d_in")
        events = []
        if not d["valid"]:
            if self.d_active is not None:
                events.append(
                    {
                        "cycle": snap.cycle,
                        "valid": 0,
                        "double": True,
                        "kind": "double_gap",
                        "source": self.d_active["source"],
                    }
                )
            return 0, events

        source = d["source"]
        opcode = d["opcode"]
        size = d["size"]
        double = bool(opcode & 1) and size >= 6
        if double:
            if self.d_active is None:
                self.d_active = {
                    "source": source,
                    "opcode": opcode,
                    "size": size,
                    "low": d["data"],
                    "cycle": snap.cycle,
                }
                events.append(
                    {
                        "cycle": snap.cycle,
                        "valid": 1,
                        "double": True,
                        "kind": "double_first",
                        "source": source,
                        "opcode": opcode,
                        "size": size,
                        "data": d["data"],
                    }
                )
                return 0, events
            active = self.d_active
            if (source, opcode, size) != (
                active["source"],
                active["opcode"],
                active["size"],
            ):
                self._violate(
                    snap.cycle,
                    "D_INTERLEAVE",
                    {"active": active, "current": {"source": source, "opcode": opcode, "size": size}},
                )
            self.d_active = None
            events.append(
                {
                    "cycle": snap.cycle,
                    "valid": 1,
                    "double": True,
                    "kind": "double_second",
                    "source": source,
                    "opcode": opcode,
                    "size": size,
                    "data": d["data"],
                    "refill": (d["data"] << 256) | active["low"],
                }
            )
            return 1 << source, events

        if self.d_active is not None:
            self._violate(
                snap.cycle,
                "D_INTERLEAVE",
                {"active": self.d_active, "current": {"source": source, "opcode": opcode, "size": size}},
            )
            self.d_active = None
        events.append(
            {
                "cycle": snap.cycle,
                "valid": 1,
                "double": False,
                "kind": "single",
                "source": source,
                "opcode": opcode,
                "size": size,
                "data": d["data"],
            }
        )
        return 1 << source, events

    def _observe_wfi(self, snap, history_ready, wait_pre=0):
        req = snap.ch("w_in")["wfiReq"]
        safe = snap.ch("w_out")["wfiSafe"]
        expected = None
        if history_ready and len(self.wfi_req_history) >= 2 and len(self.wait_pre_history) >= 1:
            expected = int(
                bool(self.wfi_req_history[-2])
                and self.wait_pre_history[-1] == 0
            )
            if safe != expected:
                self._violate(
                    snap.cycle,
                    "WFI_SAFE",
                    {
                        "observed": safe,
                        "expected": expected,
                        "req_two_ago": self.wfi_req_history[-2],
                        "wait_pre_one_ago": self.wait_pre_history[-1],
                    },
                )
        self.wfi_samples.append(
            {
                "cycle": snap.cycle,
                "req": req,
                "safe": safe,
                "wait_pre": wait_pre,
                "expected_safe": expected,
            }
        )

    def _observe_perf(self, snap):
        perf = snap.ch("p_out")
        values = [perf[f"perf_{i}"] for i in range(19)]
        # The performance path is three unreset two-stage chains in series
        # (sub-block, L2TLB, wrapper), so wait until the full six-stage history
        # has shifted out before recording observed change events.
        if self.since_reset <= 7:
            self.prev_perf = values
            return
        if self.prev_perf is not None:
            for lane, (old, new) in enumerate(zip(self.prev_perf, values)):
                if old != new:
                    self.perf_changes.append(
                        {"cycle": snap.cycle, "lane": lane, "old": old, "new": new}
                    )
        self.prev_perf = values

    def settled(self):
        return self.count == 0 and self.wait_bits == 0 and self.d_active is None

    def status(self):
        return LedgerStatus(
            cycle=self.cycle,
            count=self.count,
            wait_bits=self.wait_bits,
            accepted_q=self.accepted_q,
            consumed_r=self.consumed_r,
            offered_a=self.offered_a,
            completed_a=len(self.a_accepted),
            violations=list(self.violations),
            finished=self.settled(),
        )

    def violations_of(self, kind):
        return [v for v in self.violations if v["kind"] == kind]
