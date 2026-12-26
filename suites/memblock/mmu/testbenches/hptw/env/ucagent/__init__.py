"""HPTW Toffee test environment.

The environment binds every real HPTW port through logical channel bundles,
drives all inputs from one owner, captures all output channels in one
immutable snapshot per drive-stable phase, feeds peer responses, and records
accepted requests and responses for checking and coverage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from toffee import RisingEdge

from suites.memblock.mmu.testbenches.hptw import coverage as cov
from suites.memblock.mmu.testbenches.hptw.env.ucagent.scenario_oracle import (
    classify_pte,
    nonroot_address,
    pte_fields,
    root_address,
)
from suites.memblock.mmu.testbenches.hptw.transactions import RESPONSE_FIELDS, HptwConfig, HptwRequest

from .bundle import (
    INPUT_GROUPS,
    OUTPUT_GROUPS,
    SPEC_PORTS,
    HptwBundle,
    PortBindingError,
)
from .driver import HptwPinDriver
from .monitor import CycleObservation, HptwOutputMonitor
from .peers import BitmapResponder, MemoryResponder, PmpResponder

FLUSH_FIELDS = (
    "sfence_valid",
    "csr_satp_changed",
    "csr_vsatp_changed",
    "csr_hgatp_changed",
    "csr_priv_virtChanged",
)

FLUSH_CANCEL_KIND = {
    "sfence_valid": "sfence",
    "csr_satp_changed": "satp",
    "csr_vsatp_changed": "vsatp",
    "csr_hgatp_changed": "hgatp",
    "csr_priv_virtChanged": "priv",
}


def _zero_flush():
    return {name: 0 for name in FLUSH_FIELDS}


def _decode(snapshot: dict) -> dict:
    decoded = {}
    for name, value in snapshot.items():
        try:
            decoded[name] = value.as_int()
        except Exception:
            decoded[name] = None
    return decoded


@dataclass(frozen=True)
class CycleRecord:
    """All inputs and output snapshots for one sampled rising edge."""

    index: int
    tick: int
    inputs: dict
    observation: CycleObservation
    reset: bool
    flush: bool
    q_fire: bool
    q_accept: bool
    m_fire: bool
    b_fire: bool
    br_fire: bool
    r_fire: bool
    d_valid: bool
    pmp_addr: Optional[int]
    pmp_deny: bool

    def out(self, group: str, name: str):
        return self.observation.try_int(group, name)

    def payload(self, group: str) -> dict:
        return self.observation.payload(group)

    def response_payload(self) -> dict:
        return {name: self.out("resp", name) for name in ("valid",) + RESPONSE_FIELDS}

    def response_widths(self) -> dict:
        return self.observation.widths("resp")


@dataclass(frozen=True)
class AcceptedRecord:
    request: HptwRequest
    cycle: int
    tick: int


@dataclass(frozen=True)
class ResponseRecord:
    cycle: int
    tick: int
    payload: dict
    sampled_widths: dict
    observation: CycleObservation
    inputs: dict


@dataclass(frozen=True)
class TransactionResult:
    request: HptwRequest
    accepted: AcceptedRecord
    response: ResponseRecord
    records: tuple = field(default_factory=tuple)

    @property
    def actual(self) -> dict:
        return dict(self.response.payload)


class EnvironmentObligationError(AssertionError):
    """Raised when a test ends with unfinished environment obligations."""


class HptwEnv:
    """Transaction-facing HPTW environment over one Execution."""

    def __init__(self, dut, backend, ut_check=None):
        self.dut = dut
        self.backend = backend
        self.ut_check = ut_check
        self.clock = dut.clock
        dut.InitClock("clock")
        self.bundle = HptwBundle(dut)
        self.pmp = PmpResponder()
        self.memory = MemoryResponder()
        self.bitmap = BitmapResponder()
        self.observation_monitor = HptwOutputMonitor(self.clock, self.bundle)

        self._cfg = HptwConfig()
        self._resp_ready = 1
        self._mem_mask = 0
        self._reset_level = 1
        self._flush_drive = _zero_flush()
        self._offered = None
        self._slot_busy = False

        self.driver = HptwPinDriver(self.bundle, self._initial_inputs())
        self._edge = 0
        self.history = []
        self.accepted = []
        self.responses = []
        self.coverage_enabled = True
        self.coverage_probe = []

        self._first_after_reset = False
        self._request_context = None
        self._b_wait_run = 0
        self._r_wait_run = 0
        self._d_allowed = False
        self._saw_fault_request = None
        self._cancel_observed = None
        self._cancel_pending = None

    @property
    def monitor(self):
        return self.observation_monitor.monitor

    def _initial_inputs(self):
        return {
            "ctl": {"reset": 1, **_zero_flush()},
            "cfg": HptwConfig().fields(),
            "req": HptwRequest().fields(valid=0),
            "resp_ready": {"ready": 1},
            "mem": {"req_ready": 1, "resp_valid": 0, "resp_bits": 0, "mask": 0},
            "pmp": {"resp_ld": 0, "resp_mmio": 0},
            "bitmap": {"req_ready": 1, "resp_valid": 0, "resp_cf": 0},
            "way": {"l0_way_info": 0},
        }

    def set_config(self, cfg: HptwConfig):
        if not isinstance(cfg, HptwConfig):
            raise TypeError("cfg must be an HptwConfig")
        self._cfg = cfg
        self._stage_inputs()

    def set_resp_ready(self, ready: int):
        self._resp_ready = 1 if ready else 0
        self._stage_inputs()

    def set_mem_mask(self, mask: int):
        self._mem_mask = 1 if mask else 0
        self._stage_inputs()

    def pulse_flush(self, *names: str):
        for name in names:
            if name not in FLUSH_FIELDS:
                raise ValueError(f"unknown flush input {name!r}")
            self._flush_drive[name] = 1
        self._stage_inputs()

    def _stage_inputs(self):
        upcoming_edge = self._edge + 1
        ctl = {"reset": self._reset_level, **self._flush_drive}
        if self._offered is not None:
            request_fields = dict(self._offered[1])
        else:
            request_fields = HptwRequest().fields(valid=0)
        mem_inputs = self.memory.stage(upcoming_edge)
        mem_inputs["mask"] = self._mem_mask
        bitmap_inputs = self.bitmap.stage(upcoming_edge)
        self.driver.update(
            ctl=ctl,
            cfg=self._cfg.fields(),
            req=request_fields,
            resp_ready={"ready": self._resp_ready},
            mem=mem_inputs,
            pmp={"resp_ld": 0, "resp_mmio": 0},
            bitmap=bitmap_inputs,
            way={"l0_way_info": self.memory.way_value()},
        )

    async def _step(self):
        observation = await self.observation_monitor.recv()
        incoming = self.driver.state()

        pmp_addr = observation.try_int("pmp_req", "addr")
        if pmp_addr is None:
            # Reset does not initialize gpaddr/req_ppn/hit registers, so the
            # combinational PMP address can be unknown while the DUT is idle.
            ld, mmio = 0, 0
        else:
            ld, mmio = self.pmp.respond(pmp_addr)
        self.driver.update(pmp={"resp_ld": ld, "resp_mmio": mmio})

        await RisingEdge(self.clock)
        self._edge += 1
        inputs_at_edge = self.driver.state()
        record = self._make_record(observation, inputs_at_edge)
        self.history.append(record)
        self._post_edge(record, incoming)
        return record

    def _make_record(self, observation: CycleObservation, inputs: dict) -> CycleRecord:
        index = self._edge
        reset_active = bool(inputs["ctl"]["reset"])
        flush_active = any(bool(inputs["ctl"][name]) for name in FLUSH_FIELDS)
        q_valid = bool(inputs["req"]["valid"])
        q_ready = observation.try_int("req_ready", "ready")
        q_fire = q_valid and q_ready == 1
        q_accept = q_fire and not reset_active and not flush_active
        m_fire = observation.try_int("mem_req", "valid") == 1 and inputs["mem"]["req_ready"] == 1
        b_fire = (
            observation.try_int("bitmap_req", "valid") == 1
            and inputs["bitmap"]["req_ready"] == 1
        )
        br_fire = (
            inputs["bitmap"]["resp_valid"] == 1
            and observation.try_int("bitmap_resp_ready", "ready") == 1
        )
        r_fire = (
            observation.try_int("resp", "valid") == 1 and inputs["resp_ready"]["ready"] == 1
        )
        d_valid = inputs["mem"]["resp_valid"] == 1
        pmp_deny = bool(inputs["pmp"]["resp_ld"] or inputs["pmp"]["resp_mmio"])
        return CycleRecord(
            index=index,
            tick=observation.tick,
            inputs=inputs,
            observation=observation,
            reset=reset_active,
            flush=flush_active,
            q_fire=bool(q_fire),
            q_accept=bool(q_accept),
            m_fire=bool(m_fire),
            b_fire=bool(b_fire),
            br_fire=bool(br_fire),
            r_fire=bool(r_fire),
            d_valid=bool(d_valid),
            pmp_addr=observation.try_int("pmp_req", "addr"),
            pmp_deny=pmp_deny,
        )

    def _post_edge(self, rec: CycleRecord, previous_inputs: dict):
        coverage_ctx = self._request_context
        if rec.reset:
            self.memory.clear()
            self.bitmap.clear()
            self._offered = None
            self._slot_busy = False
            self._request_context = None
            self._d_allowed = False
            self._first_after_reset = True
        elif rec.flush:
            self.memory.clear()
            self.bitmap.clear()
            self._offered = None
            self._slot_busy = False
            self._request_context = None
            self._d_allowed = False
        else:
            if rec.q_accept:
                request = HptwRequest.from_payload(rec.inputs["req"], include_valid=True)
                accepted = AcceptedRecord(request=request, cycle=rec.index, tick=rec.tick)
                self.accepted.append(accepted)
                self._offered = None
                self._slot_busy = True
                self._request_context = {
                    "request": request,
                    "accept_cycle": rec.index,
                    "accept_tick": rec.tick,
                    "cfg": self._cfg,
                    "m_cycles": [],
                    "d_cycle": None,
                    "b_cycle": None,
                    "br_cycle": None,
                    "pmp_denied": False,
                    "d_count": 0,
                    "awaiting_d": False,
                    "awaiting_d_level": None,
                    "pte_ppn": 0,
                    "last_d_pte": None,
                    "last_d_level": None,
                    "last_d_cycle": None,
                    "saw_nonleaf": False,
                    "seen_d_pte": None,
                    "prot_count": 0,
                    "prot_cycle": None,
                    "step_open": False,
                    "pmp_deny_sampled": False,
                }
                self._d_allowed = False
            if rec.m_fire:
                address = rec.out("mem_req", "addr")
                if address is None:
                    raise AssertionError(f"M address unknown at cycle {rec.index}")
                self.memory.on_m_handshake(address, rec.index)
                self._d_allowed = True
                if self._request_context is not None:
                    self._request_context["m_cycles"].append(rec.index)
                    self._request_context["awaiting_d"] = True
                    self._request_context["awaiting_d_level"] = rec.out(
                        "refill", "level"
                    )
            if rec.d_valid and self._request_context is not None:
                ctx_now = self._request_context
                bits = rec.inputs["mem"]["resp_bits"]
                ctx_now["seen_d_pte"] = bits
                if ctx_now["d_cycle"] is None:
                    ctx_now["d_cycle"] = rec.index
                if ctx_now.get("awaiting_d") and not rec.m_fire:
                    ctx_now["d_count"] += 1
                    ctx_now["awaiting_d"] = False
                    ctx_now["last_d_cycle"] = rec.index
                    ctx_now["last_d_pte"] = bits
                    level = ctx_now.get("awaiting_d_level")
                    ctx_now["last_d_level"] = level if level is not None else 0
                    ctx_now["pte_ppn"] = (bits >> 10) & ((1 << 36) - 1)
                    cls = classify_pte(
                        ctx_now["cfg"], bits, ctx_now["last_d_level"]
                    )
                    if (
                        cls["is_pointer"]
                        and not cls["page_fault"]
                        and not cls["ppn_af"]
                    ):
                        ctx_now["saw_nonleaf"] = True
            if rec.b_fire:
                b_payload = rec.payload("bitmap_req")
                self.bitmap.on_b_handshake(b_payload, rec.index)
                if self._request_context is not None:
                    self._request_context["b_cycle"] = rec.index
            if rec.br_fire:
                self.bitmap.on_br_handshake()
                if self._request_context is not None:
                    self._request_context["br_cycle"] = rec.index
            if rec.r_fire:
                payload = rec.response_payload()
                response = ResponseRecord(
                    cycle=rec.index,
                    tick=rec.tick,
                    payload=payload,
                    sampled_widths=rec.response_widths(),
                    observation=rec.observation,
                    inputs=rec.inputs,
                )
                self.responses.append(response)
                self._slot_busy = False
                self._request_context = None
                self.memory.clear()
                self.bitmap.clear()
                self._d_allowed = False
            elif rec.pmp_deny and self._request_context is not None:
                self._request_context["pmp_denied"] = True

        self._sample_coverage(rec, previous_inputs, coverage_ctx)

        self._flush_drive = _zero_flush()
        self._stage_inputs()

    def _emit_read(self, event, **fields):
        self.coverage_probe.append(("read", event, dict(fields)))
        if self.coverage_enabled:
            cov.sample_read_event(event, **fields)

    def _emit_bits(self, event, **fields):
        self.coverage_probe.append(("bits", event, dict(fields)))
        if self.coverage_enabled:
            cov.sample_bits_event(event, **fields)

    def _emit_wait(self, channel, duration):
        self.coverage_probe.append(("wait", channel, duration))
        if self.coverage_enabled:
            cov.sample_wait_segment(channel, duration)

    def _emit_end(self, event, **fields):
        self.coverage_probe.append(("end", event, dict(fields)))
        if self.coverage_enabled:
            cov.sample_end_event(event, **fields)

    @staticmethod
    def _bitmap_enabled(cfg) -> bool:
        return bool(cfg.mbmc_BME and not cfg.mbmc_CMODE)

    def _emit_walk_event(self, ctx, observed_addr, f_level, is_first):
        if ctx is None or observed_addr is None:
            return
        cfg = ctx["cfg"]
        request = ctx["request"]
        mode9 = cfg.hgatp_mode == 9
        mode = "mode9" if mode9 else "non9"
        root = root_address(cfg, request.gvpn, mode9)
        if observed_addr == root:
            walk_kind = "root"
            base_source = ""
        else:
            walk_kind = "nonroot"
            level = f_level if f_level is not None else 0
            cand_req = nonroot_address(request.ppn, request.gvpn, level)
            cand_pte = nonroot_address(
                ctx.get("pte_ppn", 0), request.gvpn, level
            )
            if observed_addr == cand_req:
                base_source = "req_ppn"
            elif observed_addr == cand_pte:
                base_source = "pte_ppn"
            else:
                base_source = ""
        start_field = f_level if (is_first and f_level is not None) else -1
        self._emit_read(
            "walk",
            mode=mode,
            walk_kind=walk_kind,
            start_level=start_field,
            layer=f_level if f_level is not None else -1,
            base_source=base_source,
        )

    def _emit_protection_sample(self, ctx, prot_rec):
        if ctx is None or prot_rec is None:
            return
        is_first = ctx.get("prot_count", 0) == 0
        f_level = prot_rec.out("refill", "level")
        if is_first:
            ctx["start_level"] = f_level
        start_level = ctx.get("start_level")
        if start_level is None:
            start_level = f_level if f_level is not None else 0
        af_level = (start_level - ctx.get("d_count", 0)) & 3
        ld = prot_rec.inputs["pmp"]["resp_ld"]
        mmio = prot_rec.inputs["pmp"]["resp_mmio"]
        if ld:
            pmp_result = "ld_deny"
        elif mmio:
            pmp_result = "mmio_deny"
        else:
            pmp_result = "allow"
        self._emit_read("pmp_sample", pmp_result=pmp_result)
        self._emit_read("prot_sample", af_level=af_level)
        ctx["prot_cycle"] = prot_rec.index
        ctx["prot_count"] = ctx.get("prot_count", 0) + 1
        ctx["step_open"] = True
        self._emit_walk_event(ctx, prot_rec.pmp_addr, f_level, is_first)

    def _sample_coverage(self, rec: CycleRecord, previous_inputs: dict, ctx):
        prev = self.history[-2] if len(self.history) >= 2 else None
        if self._cancel_pending is not None:
            pending = self._cancel_pending
            if (
                rec.q_accept
                and pending.get("new_request") is None
                and self._request_context is not None
            ):
                pending["new_request"] = self._request_context["request"]
            if rec.r_fire:
                payload = rec.response_payload()
                new_req = pending.get("new_request")
                old_req = pending["old_request"]
                new_match = (
                    new_req is not None
                    and payload.get("id") == new_req.id
                    and payload.get("tag") == new_req.gvpn
                )
                old_match = (
                    payload.get("id") == old_req.id
                    and payload.get("tag") == old_req.gvpn
                )
                if new_match:
                    self._emit_end(
                        "cancel_aftermath", recovery="new_r_identity_matched"
                    )
                    if not pending["old_violated"]:
                        self._emit_end(
                            "cancel_aftermath", recovery="old_not_submitted"
                        )
                    self._cancel_pending = None
                else:
                    pending["old_violated"] = True
        if rec.reset:
            if ctx is not None:
                self._cancel_pending = {
                    "old_request": ctx["request"],
                    "old_violated": False,
                    "new_request": None,
                }
            if rec.out("req_ready", "ready") == 1:
                self._emit_end("reset_state", q_ready=1)
            valid_or = (
                (rec.out("mem_req", "valid") or 0)
                | (rec.out("bitmap_req", "valid") or 0)
                | (rec.out("resp", "valid") or 0)
                | (rec.out("bitmap_resp_ready", "ready") or 0)
            )
            if valid_or == 0:
                self._emit_end("reset_state", valid_or=0)
            if rec.out("refill", "level") == 3:
                self._emit_end("reset_state", refill_level=3)
            if ctx is not None:
                self._emit_end(
                    "cancel",
                    cancel_kind="reset",
                    cancel_phase=self._cancel_phase(rec, ctx),
                )
                self._cancel_observed = ("reset", ctx["request"])
            return

        if rec.flush:
            active_name = next(
                name for name in FLUSH_FIELDS if rec.inputs["ctl"][name]
            )
            if rec.inputs["req"]["valid"] == 1:
                self._emit_read("overlap_reject")
            if ctx is not None:
                self._emit_end(
                    "cancel",
                    cancel_kind=FLUSH_CANCEL_KIND[active_name],
                    cancel_phase=self._cancel_phase(rec, ctx),
                )
                self._cancel_observed = (
                    FLUSH_CANCEL_KIND[active_name],
                    ctx["request"],
                )
                self._cancel_pending = {
                    "old_request": ctx["request"],
                    "old_violated": False,
                    "new_request": None,
                }
            return

        if rec.q_accept:
            self._emit_read("accept")
            if self._first_after_reset:
                self._emit_read("reset_first_accept")
            self._first_after_reset = False
        elif rec.inputs["req"]["valid"] == 1 and rec.out("req_ready", "ready") == 0:
            self._emit_read("busy_offer")

        if rec.d_valid and not self._d_allowed and ctx is None:
            self._emit_read("orphan_d")

        for channel, fired in (
            ("m", rec.m_fire),
            ("b", rec.b_fire),
            ("br", rec.br_fire),
            ("r", rec.r_fire),
        ):
            if fired:
                self._emit_read("handshake", channel=channel)

        if ctx is not None and rec.pmp_deny and not ctx.get("pmp_deny_sampled"):
            ctx["pmp_deny_sampled"] = True
            self._emit_protection_sample(ctx, rec)
        if (
            ctx is not None
            and not rec.pmp_deny
            and not ctx.get("step_open", False)
            and rec.out("mem_req", "valid") == 1
            and prev is not None
            and (prev.out("mem_req", "valid") or 0) == 0
            and prev.index >= ctx.get("accept_cycle", 0)
        ):
            self._emit_protection_sample(ctx, prev)

        if rec.m_fire and ctx is not None:
            self._emit_walk_event(
                ctx,
                rec.out("mem_req", "addr"),
                rec.out("refill", "level"),
                False,
            )
            ctx["step_open"] = False

        if ctx is not None and prev is not None:
            mask_now = rec.inputs["mem"]["mask"] == 1
            prev_mask = prev.inputs["mem"]["mask"] == 1
            m_valid_now = rec.out("mem_req", "valid") == 1
            prev_m_valid = prev.out("mem_req", "valid") == 1
            if mask_now and not prev_mask and not m_valid_now and prev_m_valid:
                self._emit_read("mask_sample", mask_state="masked_revoke")
            elif prev_mask and not mask_now and m_valid_now:
                self._emit_read("mask_sample", mask_state="retry_unmasked")

        b_waiting = rec.out("bitmap_req", "valid") == 1 and rec.inputs["bitmap"]["req_ready"] == 0
        if b_waiting:
            self._b_wait_run += 1
        elif self._b_wait_run:
            self._emit_wait("b", "single" if self._b_wait_run == 1 else "multi")
            self._b_wait_run = 0
        r_waiting = rec.out("resp", "valid") == 1 and rec.inputs["resp_ready"]["ready"] == 0
        if r_waiting:
            self._r_wait_run += 1
        elif self._r_wait_run:
            self._emit_wait("r", "single" if self._r_wait_run == 1 else "multi")
            self._r_wait_run = 0
        if rec.b_fire and ctx is not None:
            request = ctx["request"]
            if request.jump:
                source = "fromSP" if request.fromSP else "index8"
                way_source = "jump_hitway"
            else:
                source = "normal"
                way_source = "normal_d_plus_1_way"
            timing = ""
            if request.jump and rec.index == ctx["accept_cycle"] + 1:
                timing = "jump_b_q_plus_1"
            elif (
                not request.jump
                and ctx["d_cycle"] is not None
                and rec.index == ctx["d_cycle"] + 2
            ):
                timing = "normal_b_d_plus_2"
            self._emit_bits(
                "bits_b",
                b_source=source,
                b_level=rec.out("bitmap_req", "level"),
                way_source=way_source,
                timing=timing,
            )
            if request.jump and not request.fromSP:
                self._emit_bits("bits_jump_index", jump_index=request.gvpn & 0x7)
            if not request.jump and self._bitmap_enabled(ctx["cfg"]):
                pte = ctx.get("last_d_pte")
                if pte is not None:
                    fields = pte_fields(pte)
                    if fields["v"] and fields["ppn_high"] != 0:
                        self._emit_bits(
                            "bits_filter", filter_case="high_ppn_still_b"
                        )

        if rec.br_fire and ctx is not None:
            timing = "br_after_b" if ctx["b_cycle"] == rec.index - 1 else ""
            cf = rec.inputs["bitmap"]["resp_cf"]
            self._emit_bits(
                "bits_br",
                br_cf=(cf & 1) if isinstance(cf, int) else -1,
                timing=timing,
            )

        if rec.r_fire:
            self._emit_read("release")
            payload = rec.response_payload()
            gpf = payload.get("gpf")
            gaf = payload.get("gaf")
            outcome = ""
            if gpf == 0 and gaf == 0:
                outcome = "ok"
            elif gpf == 1 and gaf == 0:
                outcome = "gpf"
            elif gpf == 0 and gaf == 1:
                outcome = (
                    "gaf_protect" if ctx and ctx["pmp_denied"] else "gaf_candidate"
                )
            contention = "none"
            zeroing = ""
            timing = ""
            if outcome == "gpf":
                zeroing = "gpf_preserves"
                if ctx is not None and ctx.get("last_d_pte") is not None:
                    cls = classify_pte(
                        ctx["cfg"],
                        ctx["last_d_pte"],
                        ctx.get("last_d_level", 0),
                    )
                    if cls["page_fault"] and cls["ppn_af"]:
                        contention = "gpf_over_candidate"
            elif outcome in ("gaf_protect", "gaf_candidate"):
                zeroing = "gaf_clears"
                if (
                    ctx is not None
                    and ctx["pmp_denied"]
                    and ctx.get("seen_d_pte") is not None
                ):
                    cls = classify_pte(
                        ctx["cfg"],
                        ctx["seen_d_pte"],
                        ctx.get("start_level") or 0,
                    )
                    if cls["page_fault"]:
                        contention = "protect_over_gpf"
            if ctx is not None:
                request = ctx["request"]
                bitmap_on = self._bitmap_enabled(ctx["cfg"])
                if (
                    request.jump
                    and ctx.get("br_cycle") is not None
                    and rec.index == ctx["br_cycle"] + 1
                ):
                    timing = "jump_br_plus_1"
                elif (
                    not request.jump
                    and not bitmap_on
                    and ctx.get("last_d_cycle") is not None
                    and rec.index == ctx["last_d_cycle"] + 1
                ):
                    timing = "bitmap_off_d_plus_1"
                elif (
                    not request.jump
                    and bitmap_on
                    and ctx.get("b_cycle") is None
                    and ctx.get("last_d_cycle") is not None
                    and rec.index == ctx["last_d_cycle"] + 2
                ):
                    timing = "bitmap_on_exempt_d_plus_2"
                elif (
                    ctx["pmp_denied"]
                    and ctx.get("prot_cycle") is not None
                    and rec.index == ctx["prot_cycle"] + 2
                ):
                    timing = "protect_gaf_sample_plus_2"
                if (
                    ctx.get("br_cycle") is not None
                    and rec.index == ctx["br_cycle"] + 1
                ):
                    self._emit_bits("bits_timing", timing="r_after_br")
                if not request.jump and ctx.get("m_cycles"):
                    if not bitmap_on:
                        self._emit_bits(
                            "bits_filter", filter_case="bitmap_disabled"
                        )
                    elif ctx.get("b_cycle") is None:
                        if ctx.get("saw_nonleaf"):
                            self._emit_bits(
                                "bits_filter", filter_case="nonleaf_no_b"
                            )
                        pte = ctx.get("last_d_pte")
                        if pte is not None:
                            cls = classify_pte(
                                ctx["cfg"],
                                pte,
                                ctx.get("last_d_level", 0),
                            )
                            if cls["page_fault"]:
                                self._emit_bits(
                                    "bits_filter", filter_case="pagefault_no_b"
                                )
            self._emit_end(
                "result",
                outcome=outcome,
                contention=contention,
                zeroing=zeroing,
                timing=timing,
            )

    @staticmethod
    def _cancel_phase(rec: CycleRecord, ctx: dict) -> str:
        if ctx["br_cycle"] is not None or ctx["b_cycle"] is not None:
            return "wait_b_br"
        if ctx["d_cycle"] is None and ctx["m_cycles"]:
            return "wait_d"
        if rec.out("resp", "valid") == 1:
            return "resp_visible"
        return "wait_d"

    async def reset(self):
        self.memory.clear()
        self.bitmap.clear()
        self._offered = None
        self._slot_busy = False
        self._resp_ready = 1
        self._mem_mask = 0
        self._flush_drive = _zero_flush()
        self._reset_level = 1
        self._stage_inputs()
        await self._step()
        await self._step()
        self._reset_level = 0
        self._first_after_reset = True
        self._stage_inputs()

    def send_request(self, request: HptwRequest) -> None:
        """Stage one request on the Q channel without advancing time.

        This is the offer event only: it neither waits for acceptance nor
        implies the request was accepted by the DUT.
        """
        if not isinstance(request, HptwRequest):
            raise TypeError("request must be an HptwRequest")
        if self._offered is not None:
            raise RuntimeError("another request is already offered")
        self._offered = (request, request.fields(valid=1))
        self._stage_inputs()

    async def wait_accept(self, timeout_cycles: int = 200) -> AcceptedRecord:
        """Advance until the staged request is accepted, returning its record."""
        if self._offered is None:
            raise RuntimeError("no request has been offered")
        request = self._offered[0]
        for _ in range(timeout_cycles):
            rec = await self._step()
            if rec.reset or rec.flush:
                raise RuntimeError("request offer was cancelled by reset/flush")
            if rec.q_accept:
                if not self.accepted or self.accepted[-1].request != request:
                    raise AssertionError("accepted request payload does not match offer")
                return self.accepted[-1]
        self._offered = None
        raise TimeoutError(f"request was not accepted within {timeout_cycles} cycles")

    async def offer_request(self, request: HptwRequest, timeout_cycles: int = 200) -> AcceptedRecord:
        """Convenience offer: send the request, then wait for its acceptance."""
        self.send_request(request)
        return await self.wait_accept(timeout_cycles=timeout_cycles)

    async def wait_response(self, timeout_cycles: int = 400) -> ResponseRecord:
        """Advance until the accepted request returns R, with sampled widths."""
        if not self._slot_busy:
            raise RuntimeError("no accepted request is awaiting a response")
        for _ in range(timeout_cycles):
            rec = await self._step()
            if rec.r_fire:
                return self.responses[-1]
        raise TimeoutError(f"response was not observed within {timeout_cycles} cycles")

    async def transact(
        self, request: HptwRequest, *, timeout_cycles: int = 400
    ) -> TransactionResult:
        accepted = await self.offer_request(request, timeout_cycles=timeout_cycles)
        response = await self.wait_response(timeout_cycles=timeout_cycles)
        records = tuple(
            rec
            for rec in self.history
            if accepted.cycle <= rec.index <= response.cycle
        )
        return TransactionResult(
            request=request, accepted=accepted, response=response, records=records
        )

    async def finish(self, observe_cycles: int = 0):
        if self._offered is not None:
            raise EnvironmentObligationError("finished with an unaccepted offered request")
        if self._slot_busy:
            raise EnvironmentObligationError("finished with an accepted request without response")
        if self.memory.current_response() is not None:
            raise EnvironmentObligationError("finished with an unconsumed memory response")
        for _ in range(observe_cycles):
            await self._step()


__all__ = [
    "AcceptedRecord",
    "CycleObservation",
    "CycleRecord",
    "EnvironmentObligationError",
    "FLUSH_FIELDS",
    "HptwBundle",
    "HptwEnv",
    "HptwOutputMonitor",
    "HptwPinDriver",
    "INPUT_GROUPS",
    "OUTPUT_GROUPS",
    "PortBindingError",
    "ResponseRecord",
    "SPEC_PORTS",
    "TransactionResult",
]
