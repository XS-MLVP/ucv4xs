"""Independent cycle model of the ProbeQueue public contract.

The model is written from the design specification and the public port
semantics only (no DUT internal signal is read).  Every cycle is evaluated on
an immutable DriveStable snapshot of all public inputs/outputs:

1. the snapshot's input values are sampled first (same-edge, all channels);
2. asynchronous reset is applied to the reset-affected state before
   combinational outputs are predicted;
3. expected outputs are derived and compared by checker.py;
4. only after a successful comparison are next-state and ledger events
   committed (first-error priority).

Oracle provenance
-----------------
* CP-ACCEPT-ALLOC / CP-VADDR / CP-FIELDS: design specification ProbeQueue.md
  OP-01..OP-08; lowest free slot allocation, vaddr={36'b0,data[2:1],addr[11:0]},
  fixed-zero probe fields.
* CP-LRSC / CP-RESVSET: design spec OP-09/OP-10/OP-17/OP-20; [47:6] block
  compare, one-cycle registered per-entry lrsc block and selected-buffer
  resvset block.
* CP-RESP-REPLAY: design spec OP-13..OP-15; matching response transitions a
  waiting entry to replay=0 (idle) or replay=1 (retry), external response has
  priority over the merged evict response.
* CP-EVICT: design spec OP-05..OP-07/OP-19; tag/data ECC evict state machine,
  low-6-bit clearing, constant probe fields, evict-done recycle and merged
  response forced replay=1.
* CP-ARB-HOLD: design spec OP-16; 10-way round-robin over 8 probe + tag/data
  evict sources and the selected output buffer with same-cycle switch.
* CP-PERF: design spec OP-11/OP-12; probe-only occupancy count, perf_0 two
  registered stages after fire, perf_1..4 three stages after the count change,
  count==2 hits no class.
* CP-RESET: design spec OP-17; only probe state/replaying, evict state and
  selected_req_valid are reset; req fields, selected bits, resvset, perf
  registers and the arbiter lastGrant are not reset.

Unreset-register boundary: the fixed Verilator build in this project is
compiled without RANDOMIZE_REG_INIT, so registers without an explicit reset
start at zero.  The model records that as a fixed build fact (not a live DUT
read).  Payload bits are nevertheless only compared when valid=1 (OP-18).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from transactions import (
    CycleSnapshot,
    EvictRequest,
    PipeRequest,
    ProbeRequest,
    block_of,
    probe_vaddr,
)


def _bits(value: int, width: int) -> int:
    return value & ((1 << width) - 1)


@dataclass
class ProbeEntry:
    state: int = 0
    replaying: int = 0
    req_addr: int = 0
    req_vaddr: int = 0
    req_param: int = 0
    req_need: int = 0
    lrsc_reg: int = 0

    def clone(self) -> "ProbeEntry":
        return replace(self)


@dataclass
class EvictEntry:
    state: int = 0
    req_addr: int = 0
    req_vaddr: int = 0
    req_way_en: int = 0
    req_clean_only: int = 0
    req_probe: int = 0
    req_probe_id: int = 0

    def clone(self) -> "EvictEntry":
        return replace(self)


@dataclass
class PipeBitsState:
    local_evict: int = 0
    local_evict_tag: int = 0
    local_evict_clean_only: int = 0
    local_evict_way_en: int = 0
    probe_param: int = 0
    probe_need_data: int = 0
    cmd: int = 0
    vaddr: int = 0
    addr: int = 0
    id: int = 0

    def clone(self) -> "PipeBitsState":
        return replace(self)

    def as_request(self) -> PipeRequest:
        return PipeRequest(
            local_evict=self.local_evict,
            local_evict_tag=self.local_evict_tag,
            local_evict_clean_only=self.local_evict_clean_only,
            local_evict_way_en=self.local_evict_way_en,
            probe_param=self.probe_param,
            probe_need_data=self.probe_need_data,
            cmd=self.cmd,
            vaddr=self.vaddr,
            addr=self.addr,
            id=self.id,
        )

    @classmethod
    def from_request(cls, req: PipeRequest) -> "PipeBitsState":
        return cls(**req.as_dict())


@dataclass
class ModelState:
    probes: list[ProbeEntry] = field(default_factory=lambda: [ProbeEntry() for _ in range(8)])
    tag: EvictEntry = field(default_factory=EvictEntry)
    data: EvictEntry = field(default_factory=EvictEntry)
    selected_req_valid: int = 0
    selected_bits: PipeBitsState = field(default_factory=PipeBitsState)
    selected_source: int = -1
    resvset_block: int = 0
    perf_valid_count: int = 0
    perf0_reg: int = 0
    perf0_reg1: int = 0
    perf1_reg: int = 0
    perf1_reg1: int = 0
    perf2_reg: int = 0
    perf2_reg1: int = 0
    perf3_reg: int = 0
    perf3_reg1: int = 0
    perf4_reg: int = 0
    perf4_reg1: int = 0
    last_grant: int = 0

    def clone(self) -> "ModelState":
        return ModelState(
            probes=[p.clone() for p in self.probes],
            tag=self.tag.clone(),
            data=self.data.clone(),
            selected_req_valid=self.selected_req_valid,
            selected_bits=self.selected_bits.clone(),
            selected_source=self.selected_source,
            resvset_block=self.resvset_block,
            perf_valid_count=self.perf_valid_count,
            perf0_reg=self.perf0_reg,
            perf0_reg1=self.perf0_reg1,
            perf1_reg=self.perf1_reg,
            perf1_reg1=self.perf1_reg1,
            perf2_reg=self.perf2_reg,
            perf2_reg1=self.perf2_reg1,
            perf3_reg=self.perf3_reg,
            perf3_reg1=self.perf3_reg1,
            perf4_reg=self.perf4_reg,
            perf4_reg1=self.perf4_reg1,
            last_grant=self.last_grant,
        )


@dataclass
class ModelEvents:
    accepted_probe: list[tuple[int, ProbeRequest]] = field(default_factory=list)
    accepted_tag: EvictRequest | None = None
    accepted_data: EvictRequest | None = None
    issued_source: int | None = None
    fire: bool = False
    t_event: bool = False
    chosen: int | None = None
    valid_sources: list[int] = field(default_factory=list)
    probe_completed: list[int] = field(default_factory=list)
    probe_retried: list[int] = field(default_factory=list)
    evict_completed: list[str] = field(default_factory=list)
    cancelled_probe: list[int] = field(default_factory=list)
    cancelled_evict: list[str] = field(default_factory=list)
    resp_event: dict[str, Any] = field(default_factory=dict)
    evict_done_consumed: dict[str, Any] = field(default_factory=dict)
    reset_edge: bool = False
    async_reset_applied: bool = False


@dataclass
class CycleResult:
    tick: int
    expected_outputs: dict[str, int]
    expected_pipe_bits: PipeRequest
    events: ModelEvents
    next_state: ModelState
    snapshot: CycleSnapshot
    pre_state: ModelState
    work_state: ModelState
    chosen_bits: PipeRequest | None
    retry_ready: bool
    out_ready: bool
    arb_ready: list[bool]


class ReferenceModel:
    """Cycle-accurate independent public-contract model."""

    def __init__(self) -> None:
        self.state = ModelState()
        self.edges = 0
        self.last_result: CycleResult | None = None

    @staticmethod
    def _arb_bits(state: ModelState, index: int) -> PipeRequest:
        if index < 8:
            entry = state.probes[index]
            return PipeRequest(
                local_evict=0,
                local_evict_tag=0,
                local_evict_clean_only=0,
                local_evict_way_en=0,
                probe_param=entry.req_param,
                probe_need_data=entry.req_need,
                cmd=0,
                vaddr=entry.req_vaddr,
                addr=entry.req_addr,
                id=index,
            )
        entry = state.tag if index == 8 else state.data
        return PipeRequest(
            local_evict=1,
            local_evict_tag=1 if index == 8 else 0,
            local_evict_clean_only=entry.req_clean_only,
            local_evict_way_en=entry.req_way_en,
            probe_param=2,
            probe_need_data=1,
            cmd=0x10,
            vaddr=(entry.req_vaddr >> 6) << 6,
            addr=(entry.req_addr >> 6) << 6,
            id=entry.req_probe_id,
        )

    @staticmethod
    def _choose(valid: list[bool], last_grant: int) -> int | None:
        if not any(valid):
            return None
        for index in range(1, 10):
            if valid[index] and last_grant < index:
                return index
        for index in range(10):
            if valid[index]:
                return index
        return None

    def step(self, snapshot: CycleSnapshot) -> CycleResult:
        pre_state = self.state.clone()
        work = pre_state.clone()
        events = ModelEvents()

        if snapshot.reset:
            events.async_reset_applied = True
            for index, entry in enumerate(work.probes):
                if pre_state.probes[index].state != 0:
                    events.cancelled_probe.append(index)
                entry.state = 0
                entry.replaying = 0
            if pre_state.tag.state != 0:
                events.cancelled_evict.append("tag")
            if pre_state.data.state != 0:
                events.cancelled_evict.append("data")
            work.tag.state = 0
            work.data.state = 0
            work.selected_req_valid = 0

        probe_ready = [entry.state == 0 for entry in work.probes]
        allocate = any(probe_ready)
        alloc_idx = next((i for i, ready in enumerate(probe_ready) if ready), None)
        accept_probe = [
            bool(allocate and alloc_idx == i and snapshot.mem_probe_valid)
            for i in range(8)
        ]

        tag_ready = work.tag.state == 0
        data_ready = work.data.state == 0
        accept_tag = bool(tag_ready and snapshot.tag_valid)
        accept_data = bool(data_ready and snapshot.data_valid)
        retry_ready = bool(tag_ready and data_ready)

        probe_valid = [
            bool(
                entry.state == 1
                and entry.lrsc_reg == 0
                and (entry.replaying == 0 or retry_ready)
            )
            for entry in work.probes
        ]
        tag_pipe_valid = work.tag.state == 1
        data_pipe_valid = work.data.state == 1
        valid_flags = [
            probe_valid[i] if i < 8 else (tag_pipe_valid if i == 8 else data_pipe_valid)
            for i in range(10)
        ]
        valid_sources = [i for i in range(10) if valid_flags[i]]

        chosen = self._choose(valid_flags, work.last_grant)
        out_valid = chosen is not None
        chosen_bits = self._arb_bits(work, chosen) if chosen is not None else None

        pipe_valid = bool(work.selected_req_valid and not work.resvset_block)
        fire = bool(snapshot.pipe_ready and pipe_valid)
        out_ready = bool((not work.selected_req_valid) or fire)
        t_event = bool(out_ready and out_valid)
        arb_ready = [
            bool(out_ready and out_valid and chosen == i) for i in range(10)
        ]

        tag_done_valid = work.tag.state == 3
        data_done_valid = work.data.state == 3
        evict_arb_valid = bool(tag_done_valid or data_done_valid)
        evict_arb_id = work.tag.req_probe_id if tag_done_valid else work.data.req_probe_id
        merged = bool((not snapshot.resp_valid) and evict_arb_valid)
        resp_valid = bool(merged or snapshot.resp_valid)
        resp_id = evict_arb_id if merged else snapshot.get("io_pipe_resp_bits_id")
        resp_replay = 1 if merged else snapshot.get("io_pipe_resp_bits_replay")
        tag_resp_ready = bool(not snapshot.resp_valid)
        data_resp_ready = bool((not tag_done_valid) and (not snapshot.resp_valid))
        done_valid = bool(snapshot.evict_done_valid)
        done_bits = snapshot.evict_done_bits
        tag_done = bool(done_valid and done_bits)
        data_done = bool(done_valid and not done_bits)

        expected: dict[str, int] = {
            "io_mem_probe_ready": 1 if allocate else 0,
            "io_tag_evict_ready": 1 if tag_ready else 0,
            "io_data_evict_ready": 1 if data_ready else 0,
            "io_pipe_req_valid": 1 if pipe_valid else 0,
            "io_perf_0_value": _bits(work.perf0_reg1, 1),
            "io_perf_1_value": _bits(work.perf1_reg1, 1),
            "io_perf_2_value": _bits(work.perf2_reg1, 1),
            "io_perf_3_value": _bits(work.perf3_reg1, 1),
            "io_perf_4_value": _bits(work.perf4_reg1, 1),
        }
        expected_pipe_bits = work.selected_bits.as_request()

        nxt = work.clone()

        input_addr = snapshot.get("io_mem_probe_bits_address")
        input_param = snapshot.get("io_mem_probe_bits_param")
        input_data = snapshot.get("io_mem_probe_bits_data")
        input_data_low = input_data & 0x7
        input_vaddr = probe_vaddr(input_addr, input_data_low)
        for i in range(8):
            entry = work.probes[i]
            nentry = nxt.probes[i]
            if accept_probe[i]:
                nentry.req_addr = input_addr
                nentry.req_vaddr = input_vaddr
                nentry.req_param = input_param
                nentry.req_need = input_data_low & 1
                nentry.lrsc_reg = (
                    1
                    if (
                        snapshot.lrsc_valid
                        and ((snapshot.lrsc_bits >> 6) & ((1 << 42) - 1))
                        == block_of(input_addr)
                    )
                    else 0
                )
            else:
                nentry.lrsc_reg = (
                    1
                    if (
                        snapshot.lrsc_valid
                        and ((snapshot.lrsc_bits >> 6) & ((1 << 42) - 1))
                        == block_of(entry.req_addr)
                    )
                    else 0
                )

            if snapshot.reset:
                nentry.state = 0
                nentry.replaying = 0
            else:
                if entry.state == 2 and resp_valid and resp_id == i:
                    nentry.state = resp_replay
                    nentry.replaying = resp_replay
                    if resp_replay == 0:
                        events.probe_completed.append(i)
                    else:
                        events.probe_retried.append(i)
                elif entry.state == 1 and arb_ready[i] and probe_valid[i]:
                    nentry.state = 2
                elif accept_probe[i]:
                    nentry.state = 1

        for kind, entry, nentry, accept, arb_index in (
            ("tag", work.tag, nxt.tag, accept_tag, 8),
            ("data", work.data, nxt.data, accept_data, 9),
        ):
            req = None
            if accept:
                if kind == "tag":
                    req = EvictRequest(
                        uid=None,
                        kind="tag",
                        addr=snapshot.get("io_tag_evict_bits_addr"),
                        vaddr=snapshot.get("io_tag_evict_bits_vaddr"),
                        way_en=snapshot.get("io_tag_evict_bits_way_en"),
                        clean_only=snapshot.get("io_tag_evict_bits_clean_only"),
                        probe=snapshot.get("io_tag_evict_bits_probe"),
                        probe_id=snapshot.get("io_tag_evict_bits_probe_id"),
                    )
                else:
                    req = EvictRequest(
                        uid=None,
                        kind="data",
                        addr=snapshot.get("io_data_evict_bits_addr"),
                        vaddr=snapshot.get("io_data_evict_bits_vaddr"),
                        way_en=snapshot.get("io_data_evict_bits_way_en"),
                        clean_only=snapshot.get("io_data_evict_bits_clean_only"),
                        probe=snapshot.get("io_data_evict_bits_probe"),
                        probe_id=snapshot.get("io_data_evict_bits_probe_id"),
                    )
                nentry.req_addr = req.addr
                nentry.req_vaddr = req.vaddr
                nentry.req_way_en = req.way_en
                nentry.req_clean_only = req.clean_only
                nentry.req_probe = req.probe
                nentry.req_probe_id = req.probe_id
            if snapshot.reset:
                nentry.state = 0
            else:
                if kind == "tag":
                    if entry.state == 3 and tag_resp_ready:
                        nentry.state = 0
                        events.evict_completed.append("tag")
                    elif entry.state == 2 and tag_done:
                        nentry.state = 3 if entry.req_probe else 0
                        if not entry.req_probe:
                            events.evict_completed.append("tag")
                    elif entry.state == 1 and arb_ready[arb_index]:
                        nentry.state = 2
                    elif accept:
                        nentry.state = 1
                else:
                    if entry.state == 3 and data_resp_ready:
                        nentry.state = 0
                        events.evict_completed.append("data")
                    elif entry.state == 2 and data_done:
                        nentry.state = 3 if entry.req_probe else 0
                        if not entry.req_probe:
                            events.evict_completed.append("data")
                    elif entry.state == 1 and arb_ready[arb_index]:
                        nentry.state = 2
                    elif accept:
                        nentry.state = 1
            if accept and not snapshot.reset and req is not None:
                if kind == "tag":
                    events.accepted_tag = req
                else:
                    events.accepted_data = req

        if snapshot.reset:
            nxt.selected_req_valid = 0
        elif t_event:
            nxt.selected_req_valid = 1
        elif fire:
            nxt.selected_req_valid = 0
        if t_event and chosen is not None and chosen_bits is not None:
            nxt.selected_bits = PipeBitsState.from_request(chosen_bits)
            nxt.selected_source = chosen

        if t_event and chosen_bits is not None:
            next_resvset = bool(
                snapshot.update_resv_set
                or (
                    snapshot.lrsc_valid
                    and ((snapshot.lrsc_bits >> 6) & ((1 << 42) - 1))
                    == block_of(chosen_bits.addr)
                )
            )
        else:
            next_resvset = bool(
                snapshot.update_resv_set
                or (
                    snapshot.lrsc_valid
                    and work.selected_req_valid
                    and ((snapshot.lrsc_bits >> 6) & ((1 << 42) - 1))
                    == block_of(work.selected_bits.addr)
                )
            )
        nxt.resvset_block = 1 if next_resvset else 0

        probe_count = sum(1 for entry in work.probes if entry.state != 0)
        nxt.perf_valid_count = probe_count
        nxt.perf0_reg = 1 if fire else 0
        nxt.perf0_reg1 = work.perf0_reg
        nxt.perf1_reg = 1 if work.perf_valid_count < 2 else 0
        nxt.perf1_reg1 = work.perf1_reg
        nxt.perf2_reg = 1 if (2 < work.perf_valid_count < 5) else 0
        nxt.perf2_reg1 = work.perf2_reg
        nxt.perf3_reg = 1 if (4 < work.perf_valid_count < 7) else 0
        nxt.perf3_reg1 = work.perf3_reg
        nxt.perf4_reg = 1 if work.perf_valid_count > 6 else 0
        nxt.perf4_reg1 = work.perf4_reg

        if t_event and chosen is not None:
            nxt.last_grant = chosen

        if not snapshot.reset:
            for i, accepted in enumerate(accept_probe):
                if accepted:
                    events.accepted_probe.append(
                        (
                            i,
                            ProbeRequest(
                                uid=None,
                                param=input_param,
                                address=input_addr,
                                data=input_data,
                            ),
                        )
                    )
            if fire:
                events.issued_source = work.selected_source
                events.fire = True
            events.t_event = t_event
            events.chosen = chosen
            events.valid_sources = valid_sources
            events.resp_event = {
                "valid": resp_valid,
                "id": resp_id,
                "replay": resp_replay,
                "merged": merged,
                "external": bool(snapshot.resp_valid),
            }
            if done_valid:
                events.evict_done_consumed = {
                    "bits": done_bits,
                    "tag_state": work.tag.state,
                    "data_state": work.data.state,
                    "tag_consumed": bool(work.tag.state == 2 and tag_done),
                    "data_consumed": bool(work.data.state == 2 and data_done),
                }
            events.reset_edge = False
        else:
            events.reset_edge = True

        return CycleResult(
            tick=snapshot.tick,
            expected_outputs=expected,
            expected_pipe_bits=expected_pipe_bits,
            events=events,
            next_state=nxt,
            snapshot=snapshot,
            pre_state=pre_state,
            work_state=work,
            chosen_bits=chosen_bits,
            retry_ready=retry_ready,
            out_ready=out_ready,
            arb_ready=arb_ready,
        )

    def commit(self, result: CycleResult) -> None:
        self.state = result.next_state
        self.edges += 1
        self.last_result = result
