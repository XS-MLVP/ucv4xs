"""Independent checker, ledgers and coverage sampling for FrontendBridge.

The checker consumes one immutable pre-edge (DriveStable) snapshot of all
exported ports per clock cycle.  It first computes every channel handshake
from that snapshot, then updates independent per-path/per-direction FIFO
ledgers, compares exported output fields through Toffee Scoreboards, checks
backpressure stability, enforces completion obligations and samples the
transaction-level coverage groups on the same consumption path.

No DUT internal state is read.  Unexported fields remain observation gaps.
"""

import asyncio
from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Dict, Mapping, Optional

from toffee import Scoreboard

from transactions import expected_output_fields


class CheckerError(AssertionError):
    """Independent contract or completion failure."""


@dataclass(frozen=True)
class PortSnapshot:
    """Immutable flat snapshot of all declared exported ports at one phase."""

    tick: int
    phase: Any
    values: Mapping[str, int]
    x_masks: Mapping[str, int]


@dataclass(frozen=True)
class ObservedTransaction:
    """One compared output transaction observed on a real output channel."""

    path: str
    channel: str
    tick: int
    fields: Mapping[str, int]
    expected: Mapping[str, int]

    def __getattr__(self, name: str) -> int:
        try:
            return self.fields[name]
        except KeyError as error:
            raise AttributeError(name) from error


class FrontendBridgeChecker:
    """Independent per-channel ledger and checker over exported ports."""

    def __init__(self, groups: Mapping[str, Any], coverage_model: Any, layout: Mapping[str, Any]):
        self.layout = layout
        self.groups = dict(groups)
        self.cov = coverage_model
        self._path_ids = {
            "icache": coverage_model.PATH_ICACHE,
            "icachectrl": coverage_model.PATH_ICACHECTRL,
            "instr_uncache": coverage_model.PATH_INSTR_UNCACHE,
        }
        self._fixed_ids = {
            "icache": coverage_model.FIXED_ICACHE_A,
            "instr_uncache": coverage_model.FIXED_INSTR_UNCACHE_A,
            "icachectrl": coverage_model.FIXED_ICACHECTRL_D,
        }
        self._cap_ids = {
            ("icache", "out_a"): coverage_model.CAP_ICACHE_A,
            ("icachectrl", "out_a"): coverage_model.CAP_ICACHECTRL_A,
            ("instr_uncache", "out_a"): coverage_model.CAP_INSTR_UNCACHE_A,
            ("icachectrl", "in_d"): coverage_model.CAP_ICACHECTRL_D,
        }
        self._channels: Dict[tuple, Dict[str, Any]] = {}
        for path, channels in self.layout.items():
            for channel, layout in channels.items():
                entry: Dict[str, Any] = {"bits": {}}
                for key, item in layout.items():
                    if key == "bits":
                        entry["bits"] = {
                            field_name: port_name
                            for field_name, (port_name, _direction, _width) in item.items()
                        }
                    else:
                        entry[key] = item[0]
                self._channels[(path, channel)] = entry

        self.scoreboards: Dict[tuple, Scoreboard] = {}
        self.stability_scoreboards: Dict[tuple, Scoreboard] = {}
        for path in self.layout:
            for channel in ("out_a", "in_d"):
                self.scoreboards[(path, channel)] = Scoreboard(
                    f"frontendbridge.{path}.{channel}"
                )
                self.stability_scoreboards[(path, channel)] = Scoreboard(
                    f"frontendbridge.{path}.{channel}.stability"
                )

        self.a_ledgers: Dict[str, Deque[Dict[str, Any]]] = {
            path: deque() for path in self.layout
        }
        self.d_ledgers: Dict[str, Deque[Dict[str, Any]]] = {
            path: deque() for path in self.layout
        }
        self.a_hold: Dict[str, Optional[Dict[str, int]]] = {
            path: None for path in self.layout
        }
        self.d_hold: Dict[str, Optional[Dict[str, int]]] = {
            path: None for path in self.layout
        }
        self.a_hold_len: Dict[str, int] = {path: 0 for path in self.layout}
        self.d_hold_len: Dict[str, int] = {path: 0 for path in self.layout}
        self.a_had_backpressure: Dict[str, bool] = {
            path: False for path in self.layout
        }
        self.d_had_backpressure: Dict[str, bool] = {
            path: False for path in self.layout
        }
        self.delivered: Dict[tuple, Deque[ObservedTransaction]] = {}
        for path in self.layout:
            self.delivered[("a", path)] = deque()
            self.delivered[("d", path)] = deque()

        self.traffic_a = coverage_model.TRAFFIC_SINGLE
        self.traffic_d = coverage_model.TRAFFIC_SINGLE
        self.accepted = {path: {"a": 0, "d": 0} for path in self.layout}
        self.delivered_count = {path: {"a": 0, "d": 0} for path in self.layout}
        self.checked_comparisons = 0
        self.hold_checks = 0
        self.last_tick: Optional[int] = None

    # ------------------------------------------------------------------
    # Snapshot helpers
    # ------------------------------------------------------------------
    def _ctrl(self, snapshot: PortSnapshot, port: str) -> bool:
        if snapshot.x_masks[port] != 0:
            raise CheckerError(
                f"unknown X/Z on control port {port} at tick {snapshot.tick}"
            )
        return bool(int(snapshot.values[port]))

    def _fields(self, snapshot: PortSnapshot, path: str, channel: str) -> Dict[str, int]:
        entry = self._channels[(path, channel)]
        result: Dict[str, int] = {}
        for field_name, port in entry["bits"].items():
            if snapshot.x_masks[port] != 0:
                raise CheckerError(
                    f"unknown X/Z on payload port {port} at tick {snapshot.tick}"
                )
            result[field_name] = int(snapshot.values[port])
        return result

    def _filtered_snapshot(self, snapshot: PortSnapshot, path: str) -> Dict[str, int]:
        prefix = self.cov.A_PORT_PREFIXES[self._path_ids[path]] + "_"
        return {
            name: int(value)
            for name, value in snapshot.values.items()
            if name.startswith(prefix)
        }

    # ------------------------------------------------------------------
    # State reset and query
    # ------------------------------------------------------------------
    def reset_state(self) -> None:
        for path in self.layout:
            self.a_ledgers[path].clear()
            self.d_ledgers[path].clear()
            self.a_hold[path] = None
            self.d_hold[path] = None
            self.a_hold_len[path] = 0
            self.d_hold_len[path] = 0
            self.a_had_backpressure[path] = False
            self.d_had_backpressure[path] = False
            self.delivered[("a", path)].clear()
            self.delivered[("d", path)].clear()

    def is_empty(self) -> bool:
        return all(
            not self.a_ledgers[path] and not self.d_ledgers[path]
            for path in self.layout
        )

    def outstanding(self) -> Dict[str, Dict[str, int]]:
        return {
            path: {
                "a": len(self.a_ledgers[path]),
                "d": len(self.d_ledgers[path]),
            }
            for path in self.layout
        }

    def pop_delivered(self, kind: str, path: str) -> Optional[ObservedTransaction]:
        queue = self.delivered[(kind, path)]
        if not queue:
            return None
        return queue.popleft()

    def set_traffic_mode(self, *, a: Any = None, d: Any = None) -> None:
        if a is not None:
            self.traffic_a = self._traffic_value(a)
        if d is not None:
            self.traffic_d = self._traffic_value(d)

    def _traffic_value(self, value: Any) -> int:
        if isinstance(value, str):
            lowered = value.lower()
            if lowered == "single":
                return self.cov.TRAFFIC_SINGLE
            if lowered == "burst":
                return self.cov.TRAFFIC_BURST
            raise ValueError(f"unknown traffic mode {value!r}")
        if value in (self.cov.TRAFFIC_SINGLE, self.cov.TRAFFIC_BURST):
            return int(value)
        raise ValueError(f"unknown traffic mode {value!r}")

    def scoreboard_status(self) -> Dict[str, Any]:
        return {
            f"{path}.{channel}": {
                "check": self.scoreboards[(path, channel)].status,
                "stability": self.stability_scoreboards[(path, channel)].status,
            }
            for path in self.layout
            for channel in ("out_a", "in_d")
        }

    # ------------------------------------------------------------------
    # Main per-snapshot consumption path
    # ------------------------------------------------------------------
    def process(self, snapshot: PortSnapshot) -> None:
        if self._ctrl(snapshot, "reset"):
            # Reset semantics are open (FBR-INT-04); do not compare during
            # reset, just keep the independent bookkeeping clear.
            self.reset_state()
            self.last_tick = snapshot.tick
            return

        self.last_tick = snapshot.tick
        events: Dict[str, Dict[str, Any]] = {}
        for path in self.layout:
            ch = self._channels
            in_a = ch[(path, "in_a")]
            out_a = ch[(path, "out_a")]
            out_d = ch[(path, "out_d")]
            in_d = ch[(path, "in_d")]

            a_in_valid = self._ctrl(snapshot, in_a["valid"])
            a_in_ready = self._ctrl(snapshot, in_a["ready"])
            a_out_valid = self._ctrl(snapshot, out_a["valid"])
            a_out_ready = self._ctrl(snapshot, out_a["ready"])
            d_in_valid = self._ctrl(snapshot, out_d["valid"])
            d_in_ready = self._ctrl(snapshot, out_d["ready"])
            d_out_valid = self._ctrl(snapshot, in_d["valid"])
            d_ready_port = in_d.get("ready")
            if d_ready_port is not None:
                d_out_ready = self._ctrl(snapshot, d_ready_port)
                d_deliver = d_out_valid and d_out_ready
                d_hold = d_out_valid and not d_out_ready
            else:
                d_out_ready = None
                d_deliver = False
                d_hold = False
            events[path] = {
                "a": {
                    "accept": a_in_valid and a_in_ready,
                    "deliver": a_out_valid and a_out_ready,
                    "hold": a_out_valid and not a_out_ready,
                    "reject": a_in_valid and not a_in_ready,
                    "out_valid": a_out_valid,
                },
                "d": {
                    "accept": d_in_valid and d_in_ready,
                    "deliver": d_deliver,
                    "consume": d_out_valid if d_ready_port is None else False,
                    "hold": d_hold,
                    "reject": d_in_valid and not d_in_ready,
                    "out_valid": d_out_valid,
                },
            }

        # Apply path updates after all channels were classified from the same
        # immutable snapshot (no path waits on another path's response).
        for path in self.layout:
            self._process_a(path, snapshot, events[path]["a"])
            self._process_d(path, snapshot, events[path]["d"])

        self._sample_independence(snapshot, events)

    def _process_a(self, path: str, snapshot: PortSnapshot, ev: Dict[str, Any]) -> None:
        cov = self.cov
        ledger = self.a_ledgers[path]
        pre_occ = len(ledger)

        # Unexpected output detection before accepting any new item.
        if ev["out_valid"] and not ledger:
            raise CheckerError(
                f"{path} out_a_valid=1 with empty independent ledger at tick {snapshot.tick}"
            )

        # Backpressure stability comparator on out_a valid/payload.
        actual_out: Optional[Dict[str, int]] = None
        if ev["out_valid"]:
            actual_out = self._fields(snapshot, path, "out_a")
        prev_hold = self.a_hold[path]
        if prev_hold is not None:
            if not ev["out_valid"]:
                raise CheckerError(
                    f"{path} out_a_valid dropped during backpressure at tick {snapshot.tick}"
                )
            self.stability_scoreboards[(path, "out_a")].check(
                expected=prev_hold, actual=actual_out
            )
            self.hold_checks += 1
            if ev["deliver"]:
                self.a_hold[path] = None
                self.a_hold_len[path] = 0
            else:
                self.a_hold[path] = actual_out
                self.a_hold_len[path] += 1
        elif ev["hold"]:
            self.a_hold[path] = actual_out
            self.a_hold_len[path] = 1
            self.a_had_backpressure[path] = True

        delivered_record: Optional[ObservedTransaction] = None
        if ev["deliver"]:
            if not ledger:
                raise CheckerError(
                    f"{path} out_a delivery with empty ledger at tick {snapshot.tick}"
                )
            entry = ledger.popleft()
            expected = entry["fields"]
            self.scoreboards[(path, "out_a")].check(
                expected=expected, actual=actual_out
            )
            self.checked_comparisons += 1
            self.delivered_count[path]["a"] += 1
            bp_flag = self.a_had_backpressure[path]
            if path in ("icache", "instr_uncache"):
                cov.sample_fixed_fields(
                    self.groups["fixed_fields"],
                    snapshot.values,
                    self._fixed_ids[path],
                    backpressure=bp_flag,
                )
            self.a_had_backpressure[path] = False
            delivered_record = ObservedTransaction(
                path=path,
                channel="out_a",
                tick=snapshot.tick,
                fields=actual_out,
                expected=expected,
            )
            self.delivered[("a", path)].append(delivered_record)

        if ev["accept"]:
            input_fields = self._fields(snapshot, path, "in_a")
            expected_out = expected_output_fields(path, "out_a", input_fields)
            ledger.append({"fields": expected_out, "tick": snapshot.tick})
            self.accepted[path]["a"] += 1

        post_occ = len(ledger)

        # Transaction-level coverage sampling on the same consumption path.
        path_snap = self._filtered_snapshot(snapshot, path)
        if ev["hold"]:
            bp_len = (
                cov.BP_ONE_CYCLE if self.a_hold_len[path] <= 1 else cov.BP_MULTI_CYCLE
            )
        else:
            bp_len = cov.NOT_APPLICABLE
        cov.sample_a_transport(
            self.groups["a_transport"],
            path_snap,
            traffic=self.traffic_a,
            bp_len=bp_len,
            occupancy=pre_occ,
            field_checked=delivered_record is not None,
        )
        if (path, "out_a") in self._cap_ids:
            cap_id = self._cap_ids[(path, "out_a")]
            if ev["reject"]:
                cov.sample_capacity(
                    self.groups["capacity"], cap_id, pre_occ, cov.CAP_EVENT_REJECT_FULL
                )
            if ev["accept"] and ev["deliver"]:
                cov.sample_capacity(
                    self.groups["capacity"], cap_id, post_occ, cov.CAP_EVENT_SAME_CYCLE
                )
            elif ev["accept"]:
                cov.sample_capacity(
                    self.groups["capacity"], cap_id, post_occ, cov.CAP_EVENT_ACCEPT
                )
            elif ev["deliver"]:
                cov.sample_capacity(
                    self.groups["capacity"],
                    cap_id,
                    post_occ,
                    cov.CAP_EVENT_DEQUEUE_RECOVERY,
                )

    def _process_d(self, path: str, snapshot: PortSnapshot, ev: Dict[str, Any]) -> None:
        cov = self.cov
        ledger = self.d_ledgers[path]
        pre_occ = len(ledger)
        has_ready = self._channels[(path, "in_d")].get("ready") is not None

        if ev["out_valid"] and not ledger:
            raise CheckerError(
                f"{path} in_d_valid=1 with empty independent ledger at tick {snapshot.tick}"
            )

        actual_out: Optional[Dict[str, int]] = None
        if ev["out_valid"]:
            actual_out = self._fields(snapshot, path, "in_d")
        prev_hold = self.d_hold[path]
        if prev_hold is not None:
            if not ev["out_valid"]:
                raise CheckerError(
                    f"{path} in_d_valid dropped during backpressure at tick {snapshot.tick}"
                )
            self.stability_scoreboards[(path, "in_d")].check(
                expected=prev_hold, actual=actual_out
            )
            self.hold_checks += 1
            if ev["deliver"]:
                self.d_hold[path] = None
                self.d_hold_len[path] = 0
            else:
                self.d_hold[path] = actual_out
                self.d_hold_len[path] += 1
        elif ev["hold"]:
            self.d_hold[path] = actual_out
            self.d_hold_len[path] = 1
            self.d_had_backpressure[path] = True

        delivered_record: Optional[ObservedTransaction] = None
        output_event = ev["deliver"] or ev["consume"]
        if output_event:
            if not ledger:
                raise CheckerError(
                    f"{path} in_d output with empty ledger at tick {snapshot.tick}"
                )
            entry = ledger.popleft()
            expected = entry["fields"]
            self.scoreboards[(path, "in_d")].check(
                expected=expected, actual=actual_out
            )
            self.checked_comparisons += 1
            self.delivered_count[path]["d"] += 1
            bp_flag = self.d_had_backpressure[path]
            if path == "icachectrl":
                cov.sample_fixed_fields(
                    self.groups["fixed_fields"],
                    snapshot.values,
                    self._fixed_ids[path],
                    backpressure=bp_flag,
                )
            self.d_had_backpressure[path] = False
            delivered_record = ObservedTransaction(
                path=path,
                channel="in_d",
                tick=snapshot.tick,
                fields=actual_out,
                expected=expected,
            )
            self.delivered[("d", path)].append(delivered_record)

        if ev["accept"]:
            input_fields = self._fields(snapshot, path, "out_d")
            expected_out = expected_output_fields(path, "in_d", input_fields)
            ledger.append({"fields": expected_out, "tick": snapshot.tick})
            self.accepted[path]["d"] += 1

        post_occ = len(ledger)

        path_snap = self._filtered_snapshot(snapshot, path)
        if ev["hold"]:
            bp_len = (
                cov.BP_ONE_CYCLE if self.d_hold_len[path] <= 1 else cov.BP_MULTI_CYCLE
            )
        else:
            bp_len = cov.NOT_APPLICABLE
        occupancy = pre_occ if path == "icachectrl" else cov.NOT_APPLICABLE
        cov.sample_d_transport(
            self.groups["d_transport"],
            path_snap,
            traffic=self.traffic_d,
            bp_len=bp_len,
            occupancy=occupancy,
            field_checked=delivered_record is not None,
        )
        if path == "icachectrl":
            cap_id = self._cap_ids[(path, "in_d")]
            if ev["reject"]:
                cov.sample_capacity(
                    self.groups["capacity"], cap_id, pre_occ, cov.CAP_EVENT_REJECT_FULL
                )
            if ev["accept"] and ev["deliver"]:
                cov.sample_capacity(
                    self.groups["capacity"], cap_id, post_occ, cov.CAP_EVENT_SAME_CYCLE
                )
            elif ev["accept"]:
                cov.sample_capacity(
                    self.groups["capacity"], cap_id, post_occ, cov.CAP_EVENT_ACCEPT
                )
            elif ev["deliver"]:
                cov.sample_capacity(
                    self.groups["capacity"],
                    cap_id,
                    post_occ,
                    cov.CAP_EVENT_DEQUEUE_RECOVERY,
                )

    def _sample_independence(
        self, snapshot: PortSnapshot, events: Dict[str, Dict[str, Any]]
    ) -> None:
        cov = self.cov
        stall_path = cov.NOT_APPLICABLE
        stall_isolated = False
        for path in self.layout:
            a_ev = events[path]["a"]
            if a_ev["hold"] and len(self.a_ledgers[path]) >= 4:
                stall_path = self._path_ids[path]
                for other in self.layout:
                    if other == path:
                        continue
                    oe = events[other]
                    if any(
                        (
                            oe["a"]["accept"],
                            oe["a"]["deliver"],
                            oe["d"]["accept"],
                            oe["d"]["deliver"],
                            oe["d"]["consume"],
                            oe["a"]["out_valid"],
                            oe["d"]["out_valid"],
                        )
                    ):
                        stall_isolated = True
                        break
                break
        cov.sample_independence(
            self.groups["independence"],
            snapshot.values,
            stall_path=stall_path,
            stall_isolated=stall_isolated,
        )
