from collections import deque
from dataclasses import dataclass, field
from typing import Optional

from toffee import (
    Bundle,
    DriveStable,
    Execution,
    FallingEdge,
    RisingEdge,
    Scoreboard,
    XCommClockBackend,
)

from suites.memblock.dcache.testbenches.writeback_queue.coverage.ucagent import FunctionalCoverage


INPUT_SCHEMA = {
    "reset": "reset",
    "io_req_valid": "io_req_valid",
    "io_req_bits_param": "io_req_bits_param",
    "io_req_bits_voluntary": "io_req_bits_voluntary",
    "io_req_bits_hasData": "io_req_bits_hasData",
    "io_req_bits_corrupt": "io_req_bits_corrupt",
    "io_req_bits_addr": "io_req_bits_addr",
    "io_req_bits_data": "io_req_bits_data",
    "io_mem_release_0_ready": "io_mem_release_0_ready",
    "io_mem_release_1_ready": "io_mem_release_1_ready",
    "io_mem_grant_0_valid": "io_mem_grant_0_valid",
    "io_mem_grant_0_bits_source": "io_mem_grant_0_bits_source",
    "io_mem_grant_1_valid": "io_mem_grant_1_valid",
    "io_mem_grant_1_bits_source": "io_mem_grant_1_bits_source",
    "io_miss_req_conflict_check_0_valid": "io_miss_req_conflict_check_0_valid",
    "io_miss_req_conflict_check_0_bits": "io_miss_req_conflict_check_0_bits",
    "io_miss_req_conflict_check_1_valid": "io_miss_req_conflict_check_1_valid",
    "io_miss_req_conflict_check_1_bits": "io_miss_req_conflict_check_1_bits",
    "io_miss_req_conflict_check_2_valid": "io_miss_req_conflict_check_2_valid",
    "io_miss_req_conflict_check_2_bits": "io_miss_req_conflict_check_2_bits",
    "io_miss_req_conflict_check_3_valid": "io_miss_req_conflict_check_3_valid",
    "io_miss_req_conflict_check_3_bits": "io_miss_req_conflict_check_3_bits",
}

OUTPUT_SCHEMA = {
    "io_req_ready": "io_req_ready",
    "io_mem_release_0_valid": "io_mem_release_0_valid",
    "io_mem_release_0_bits_opcode": "io_mem_release_0_bits_opcode",
    "io_mem_release_0_bits_param": "io_mem_release_0_bits_param",
    "io_mem_release_0_bits_size": "io_mem_release_0_bits_size",
    "io_mem_release_0_bits_source": "io_mem_release_0_bits_source",
    "io_mem_release_0_bits_address": "io_mem_release_0_bits_address",
    "io_mem_release_0_bits_data": "io_mem_release_0_bits_data",
    "io_mem_release_0_bits_corrupt": "io_mem_release_0_bits_corrupt",
    "io_mem_release_1_valid": "io_mem_release_1_valid",
    "io_mem_release_1_bits_opcode": "io_mem_release_1_bits_opcode",
    "io_mem_release_1_bits_param": "io_mem_release_1_bits_param",
    "io_mem_release_1_bits_size": "io_mem_release_1_bits_size",
    "io_mem_release_1_bits_source": "io_mem_release_1_bits_source",
    "io_mem_release_1_bits_address": "io_mem_release_1_bits_address",
    "io_mem_release_1_bits_data": "io_mem_release_1_bits_data",
    "io_mem_release_1_bits_corrupt": "io_mem_release_1_bits_corrupt",
    "io_mem_grant_0_ready": "io_mem_grant_0_ready",
    "io_mem_grant_1_ready": "io_mem_grant_1_ready",
    "io_block_miss_req_0": "io_block_miss_req_0",
    "io_block_miss_req_1": "io_block_miss_req_1",
    "io_block_miss_req_2": "io_block_miss_req_2",
    "io_block_miss_req_3": "io_block_miss_req_3",
    "io_perf_0_value": "io_perf_0_value",
    "io_perf_1_value": "io_perf_1_value",
    "io_perf_2_value": "io_perf_2_value",
    "io_perf_3_value": "io_perf_3_value",
    "io_perf_4_value": "io_perf_4_value",
}

PORT_SCHEMA = {**INPUT_SCHEMA, **OUTPUT_SCHEMA}

DATA_MASK = (1 << 256) - 1
ADDR_MASK = (1 << 48) - 1
DATA512_MASK = (1 << 512) - 1


def bind_inputs(dut):
    return Bundle.bind(dut, INPUT_SCHEMA)


def bind_outputs(dut):
    return Bundle.bind(dut, OUTPUT_SCHEMA)


def bind_ports(dut):
    return Bundle.bind(dut, PORT_SCHEMA)


def expected_opcode(has_data: int, voluntary: int) -> int:
    return 0b100 | ((int(voluntary) & 1) << 1) | (int(has_data) & 1)


def check_response_beat(checker, request, channel, payload, beat_index):
    expected_fields = {
        "channel": request.channel,
        "address": request.addr,
        "opcode": request.opcode,
        "param": request.param,
        "size": 6,
        "corrupt": request.corrupt,
    }
    actual_fields = {
        "channel": channel,
        "address": payload["address"],
        "opcode": payload["opcode"],
        "param": payload["param"],
        "size": payload["size"],
        "corrupt": payload["corrupt"],
    }
    checker.check(expected=expected_fields, actual=actual_fields)
    if not request.hasData:
        expected_data = 0
    elif beat_index == 0:
        expected_data = request.data & DATA_MASK
    elif beat_index == 1:
        expected_data = (request.data >> 256) & DATA_MASK
    else:
        expected_data = None
    checker.check(expected=expected_data, actual=payload["data"])


def check_hold_snapshot(checker, held, current, channel):
    checker.check(expected=held, actual=current)


def expected_block_output(active_addresses, valid, bits):
    if not valid:
        return 0
    block = bits >> 6
    return int(any((address >> 6) == block for address in active_addresses))


def check_block_outputs(checker, active_addresses, conflicts, observed):
    for i, (valid, bits) in enumerate(conflicts):
        expected = expected_block_output(active_addresses, valid, bits)
        checker.check(expected=expected, actual=observed[i])


def check_expected_ready(checker, active_addresses, req_addr, actual_ready):
    expected_ready = int(
        len(active_addresses) < 18 and req_addr not in active_addresses
    )
    checker.check(expected=expected_ready, actual=actual_ready)


def check_ack_ready(checker, waiting_sources, source, channel, actual_ready):
    checker.check(expected=int(source in waiting_sources), actual=actual_ready)


def check_no_outstanding(checker, count):
    checker.check(expected=0, actual=count)


@dataclass(frozen=True)
class Request:
    addr: int
    data: int = 0
    param: int = 0
    voluntary: int = 1
    hasData: int = 0
    corrupt: int = 0

    def __post_init__(self):
        if not 0 <= self.addr <= ADDR_MASK:
            raise ValueError(f"addr out of 48-bit range: {self.addr:#x}")
        if self.addr & 0x3F:
            raise ValueError(f"request address must be 64B aligned: {self.addr:#x}")
        if not 0 <= self.data <= DATA512_MASK:
            raise ValueError("data out of 512-bit range")
        if not 0 <= self.param <= 7:
            raise ValueError(f"param out of 3-bit range: {self.param}")
        for name in ("voluntary", "hasData", "corrupt"):
            if getattr(self, name) not in (0, 1):
                raise ValueError(f"{name} must be 0 or 1")

    @property
    def channel(self) -> int:
        return (self.addr >> 6) & 1

    @property
    def beats(self) -> int:
        return 2 if self.hasData else 1

    @property
    def opcode(self) -> int:
        return expected_opcode(self.hasData, self.voluntary)


@dataclass(frozen=True)
class Response:
    channel: int
    source: int
    opcode: int
    param: int
    size: int
    address: int
    corrupt: int
    beat_data: tuple
    request: Optional[Request] = None

    @property
    def beats(self) -> int:
        return len(self.beat_data)


@dataclass
class _Entry:
    request: Request
    source: Optional[int] = None
    beats_seen: int = 0
    beat_data: list = field(default_factory=list)
    c_complete: bool = False
    acked: bool = False


class WritebackQueueEnv:
    def __init__(self, dut, capture_coverage=True):
        self.dut = dut
        self.dut.InitClock("clock")
        self.inputs = bind_inputs(dut)
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.outputs = bind_outputs(dut)
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.checker = Scoreboard("writeback_queue.env", max_differences=1000)
        self.coverage = FunctionalCoverage(capture=capture_coverage)
        self.entries: list[_Entry] = []
        self.responses: deque[Response] = deque()
        self.response_history: list[Response] = []
        self.released_addresses: list[int] = []
        self.probe_released_addresses: list[int] = []
        self._isolation_pending = None
        self.cycles = 0
        self.c_ready = [1, 1]
        self.conflicts = [(0, 0) for _ in range(4)]
        self._held_c = [None, None]
        self._closed = False

    def close(self):
        if not self._closed:
            self.backend.close()
            self._closed = True

    def _require_open(self):
        if self._closed:
            raise RuntimeError("WritebackQueueEnv is closed")

    def _read(self, snapshot, name):
        return snapshot[name].as_int()

    def set_c_ready(self, channel: int, ready: int):
        if channel not in (0, 1):
            raise ValueError("C channel must be 0 or 1")
        self.c_ready[channel] = int(bool(ready))

    def set_c_ready_all(self, ready: int):
        self.c_ready = [int(bool(ready)), int(bool(ready))]

    def set_conflicts(self, checks):
        if len(checks) != 4:
            raise ValueError("exactly four miss conflict checks are required")
        normalized = []
        for valid, bits in checks:
            if bits & 0x3F:
                raise ValueError(f"conflict check address must be 64B aligned: {bits:#x}")
            if not 0 <= bits <= ADDR_MASK:
                raise ValueError(f"conflict check bits out of 48-bit range: {bits:#x}")
            normalized.append((int(bool(valid)), bits))
        self.conflicts = normalized

    def _input_values(self, reset, req, grants):
        values = {
            "reset": int(bool(reset)),
            "io_req_valid": 0,
            "io_req_bits_param": 0,
            "io_req_bits_voluntary": 0,
            "io_req_bits_hasData": 0,
            "io_req_bits_corrupt": 0,
            "io_req_bits_addr": 0,
            "io_req_bits_data": 0,
            "io_mem_release_0_ready": self.c_ready[0],
            "io_mem_release_1_ready": self.c_ready[1],
            "io_mem_grant_0_valid": 0,
            "io_mem_grant_0_bits_source": 0,
            "io_mem_grant_1_valid": 0,
            "io_mem_grant_1_bits_source": 0,
        }
        if req is not None:
            values.update(
                {
                    "io_req_valid": 1,
                    "io_req_bits_param": req.param,
                    "io_req_bits_voluntary": req.voluntary,
                    "io_req_bits_hasData": req.hasData,
                    "io_req_bits_corrupt": req.corrupt,
                    "io_req_bits_addr": req.addr,
                    "io_req_bits_data": req.data,
                }
            )
        for i in (0, 1):
            if grants[i] is not None:
                values[f"io_mem_grant_{i}_valid"] = 1
                values[f"io_mem_grant_{i}_bits_source"] = int(grants[i]) & 0x3F
        for i, (valid, bits) in enumerate(self.conflicts):
            values[f"io_miss_req_conflict_check_{i}_valid"] = valid
            values[f"io_miss_req_conflict_check_{i}_bits"] = bits
        return values

    def _snapshot_c(self, snapshot, channel):
        prefix = f"io_mem_release_{channel}_bits_"
        valid = self._read(snapshot, f"io_mem_release_{channel}_valid")
        payload = {
            "valid": valid,
            "opcode": self._read(snapshot, prefix + "opcode"),
            "param": self._read(snapshot, prefix + "param"),
            "size": self._read(snapshot, prefix + "size"),
            "source": self._read(snapshot, prefix + "source"),
            "address": self._read(snapshot, prefix + "address"),
            "data": self._read(snapshot, prefix + "data"),
            "corrupt": self._read(snapshot, prefix + "corrupt"),
        }
        return payload

    def _active_addresses(self):
        return [entry.request.addr for entry in self.entries if not entry.acked]

    def _check_block_outputs(self, snapshot):
        observed = [
            self._read(snapshot, f"io_block_miss_req_{i}") for i in range(4)
        ]
        check_block_outputs(
            self.checker,
            self._active_addresses(),
            self.conflicts,
            observed,
        )

    def _check_c_stability(self, snapshots):
        for channel in (0, 1):
            current = snapshots[channel]
            held = self._held_c[channel]
            if held is not None:
                check_hold_snapshot(self.checker, held, current, channel)
                if current["valid"] and not self.c_ready[channel]:
                    candidates = [
                        entry
                        for entry in self.entries
                        if not entry.acked
                        and not entry.c_complete
                        and entry.request.addr == current["address"]
                    ]
                    if candidates:
                        entry = candidates[0]
                        if not entry.request.hasData and entry.beats_seen == 0:
                            self.coverage.sample_backpressure("single_beat_hold")
                        elif entry.request.hasData and entry.beats_seen == 1:
                            self.coverage.sample_backpressure(
                                "double_beat_between_hold"
                            )
            if current["valid"] and not self.c_ready[channel]:
                self._held_c[channel] = current
            else:
                self._held_c[channel] = None

    def _observe_request(self, req, snapshot):
        ready = self._read(snapshot, "io_req_ready")
        check_expected_ready(
            self.checker,
            self._active_addresses(),
            req.addr,
            ready,
        )
        if ready:
            self.entries.append(_Entry(request=req))
            self.coverage.sample_accept("accepted", req.channel)
            self.coverage.sample_concurrency(len(self.entries))
            return True
        if any(entry.request.addr == req.addr for entry in self.entries):
            self.coverage.sample_accept("duplicate_blocked", -1)
        elif len(self.entries) >= 18:
            self.coverage.sample_accept("full_blocked", -1)
        return False

    def _active_source_conflict(self, entry, source):
        return any(
            other is not entry and other.source == source
            for other in self.entries
            if not other.acked
        )

    def _observe_c_fire(self, channel, payload):
        address = payload["address"]
        candidates = [
            entry
            for entry in self.entries
            if entry.request.addr == address and not entry.c_complete
        ]
        if len(candidates) != 1:
            self.checker.check(expected=1, actual=len(candidates))
        entry = candidates[0]
        request = entry.request
        check_response_beat(
            self.checker,
            request,
            channel,
            payload,
            entry.beats_seen,
        )
        if entry.source is None:
            if self._active_source_conflict(entry, payload["source"]):
                self.checker.check(
                    expected="unique_active_source",
                    actual=f"duplicate:{payload['source']:#x}",
                )
            entry.source = payload["source"]
        else:
            self.checker.check(expected=entry.source, actual=payload["source"])
        entry.beat_data.append(payload["data"])
        entry.beats_seen += 1
        if entry.beats_seen > request.beats:
            self.checker.check(expected=request.beats, actual=entry.beats_seen)
        active_entries = [item for item in self.entries if not item.acked]
        if (
            len(active_entries) >= 2
            and all(item.source is not None for item in active_entries)
        ):
            active_sources = [item.source for item in active_entries]
            if len(active_sources) == len(set(active_sources)):
                self.coverage.sample_concurrency(
                    outstanding=-1,
                    completion_channel=-1,
                    source_behavior="unique_inflight",
                )
        if request.hasData and entry.beats_seen == 2:
            self.coverage.sample_concurrency(
                outstanding=-1,
                completion_channel=-1,
                source_behavior="multi_beat_stable",
            )
        if entry.beats_seen == request.beats:
            entry.c_complete = True
            response = Response(
                channel=channel,
                source=entry.source,
                opcode=payload["opcode"],
                param=payload["param"],
                size=payload["size"],
                address=address,
                corrupt=payload["corrupt"],
                beat_data=tuple(entry.beat_data),
                request=request,
            )
            self.responses.append(response)
            self.response_history.append(response)
            data_order = None
            if request.hasData and len(entry.beat_data) == 2:
                low_expected = request.data & DATA_MASK
                high_expected = (request.data >> 256) & DATA_MASK
                if (
                    entry.beat_data[0] == low_expected
                    and entry.beat_data[1] == high_expected
                ):
                    data_order = "low_then_high"
                else:
                    data_order = "other_order"
            self.coverage.sample_release(
                payload["opcode"], channel, entry.beats_seen, data_order
            )
            self.coverage.sample_concurrency(
                outstanding=-1,
                completion_channel=channel,
            )
            if not request.voluntary:
                entry.acked = True
                self.entries.remove(entry)
                self.released_addresses.append(request.addr)
                self.probe_released_addresses.append(request.addr)

    def _observe_grant(self, channel, source, ready):
        matching = [
            entry
            for entry in self.entries
            if entry.source == source and entry.c_complete and not entry.acked
        ]
        waiting_sources = {
            entry.source
            for entry in self.entries
            if entry.source is not None and entry.c_complete and not entry.acked
        }
        check_ack_ready(self.checker, waiting_sources, source, channel, ready)
        if ready and len(matching) == 1:
            matched = matching[0]
            matched.acked = True
            self.entries.remove(matched)
            self.released_addresses.append(matched.request.addr)
            self.coverage.sample_ack(ack_outcome="matching_released")
            others = [item for item in self.entries if not item.acked]
            if others:
                self._isolation_pending = {
                    "released_addr": matched.request.addr,
                    "other_addrs": {item.request.addr for item in others},
                }
        elif not ready and len(matching) == 0 and source not in waiting_sources:
            self.coverage.sample_ack(ack_outcome="mismatch_kept")

    def c_payload(self, snapshot, channel=0):
        if channel not in (0, 1):
            raise ValueError("C channel must be 0 or 1")
        return self._snapshot_c(snapshot, channel)

    def block_outputs(self, snapshot):
        return [self._read(snapshot, f"io_block_miss_req_{i}") for i in range(4)]

    def _sample_block_observation(self, checks, observed_output):
        active_entries = [entry for entry in self.entries if not entry.acked]
        active_addresses = [entry.request.addr for entry in active_entries]
        for (valid, bits), observed in zip(checks, observed_output):
            if not valid:
                if observed == 0:
                    self.coverage.sample_block("invalid_unblocked")
                continue
            active_match = [
                entry
                for entry in active_entries
                if (entry.request.addr >> 6) == (bits >> 6)
            ]
            if active_match:
                if observed == 1:
                    self.coverage.sample_block("same_block_blocked")
                    for entry in active_match:
                        if entry.c_complete and entry.request.voluntary:
                            self.coverage.sample_ack(hold_until_ack="release_held")
                continue
            if observed == 0:
                if any((addr >> 6) == (bits >> 6) for addr in self.released_addresses):
                    self.coverage.sample_block("released_unblocked")
                    if any((addr >> 6) == (bits >> 6) for addr in self.probe_released_addresses):
                        self.coverage.sample_ack(hold_until_ack="probe_released_on_c")
                else:
                    self.coverage.sample_block("other_block_unblocked")
        if self._isolation_pending is not None:
            pending = self._isolation_pending
            self._isolation_pending = None
            active_set = set(active_addresses)
            if (
                pending["released_addr"] not in active_set
                and pending["other_addrs"].issubset(active_set)
            ):
                released_lanes = [
                    observed
                    for (valid, bits), observed in zip(checks, observed_output)
                    if valid
                    and (bits >> 6) == (pending["released_addr"] >> 6)
                ]
                if released_lanes and all(value == 0 for value in released_lanes):
                    for addr in pending["other_addrs"]:
                        if not any(
                            valid
                            and (bits >> 6) == (addr >> 6)
                            and observed == 1
                            for (valid, bits), observed in zip(
                                checks, observed_output
                            )
                        ):
                            break
                    else:
                        self.coverage.sample_ack(
                            ack_isolation="only_matching_released"
                        )

    async def sample_block_outputs(self, checks, cycles=1):
        self._require_open()
        self.set_conflicts(checks)
        samples = []
        async with Execution(self.backend):
            for _ in range(cycles):
                snapshot, _ = await self._cycle(check_blocks=False)
                observed = self.block_outputs(snapshot)
                samples.append(observed)
                self._sample_block_observation(checks, observed)
        return samples

    async def _cycle(self, *, reset=0, req=None, grants=(None, None), check_blocks=True):
        self._require_open()
        values = self._input_values(reset, req, grants)
        await FallingEdge(self.dut.clock)
        self.inputs.drive(values)
        await DriveStable(self.dut.clock)
        snapshot = self.outputs.sample()
        snapshots_c = [self._snapshot_c(snapshot, ch) for ch in (0, 1)]
        if check_blocks:
            self._check_block_outputs(snapshot)
        self._check_c_stability(snapshots_c)

        request_accepted = None
        if req is not None:
            request_accepted = self._observe_request(req, snapshot)
        for channel in (0, 1):
            if snapshots_c[channel]["valid"] and self.c_ready[channel]:
                self._observe_c_fire(channel, snapshots_c[channel])
        for channel in (0, 1):
            if grants[channel] is not None:
                ready = self._read(snapshot, f"io_mem_grant_{channel}_ready")
                self._observe_grant(channel, grants[channel], ready)
        await RisingEdge(self.dut.clock)
        self.cycles += 1
        return snapshot, request_accepted

    async def reset(self, cycles=2, observe_cycles=1):
        self._require_open()
        self.entries.clear()
        self.responses.clear()
        self.response_history.clear()
        self.released_addresses.clear()
        self.probe_released_addresses.clear()
        self._isolation_pending = None
        self._held_c = [None, None]
        self.c_ready = [0, 0]
        self.conflicts = [(0, 0) for _ in range(4)]
        async with Execution(self.backend):
            for _ in range(cycles):
                await self._cycle(reset=1)
            for _ in range(observe_cycles):
                await self._cycle(reset=0)
        self.c_ready = [1, 1]

    async def try_offer(self, request, cycles=1):
        self._require_open()
        accepted = False
        last_snapshot = None
        async with Execution(self.backend):
            for _ in range(cycles):
                last_snapshot, accepted = await self._cycle(req=request)
                if accepted:
                    break
        return accepted, last_snapshot

    async def offer(self, request, timeout_cycles=20):
        accepted, snapshot = await self.try_offer(request, cycles=timeout_cycles)
        if not accepted:
            raise TimeoutError(
                f"request at {request.addr:#x} was not accepted within {timeout_cycles} cycles"
            )
        return request

    async def step(self, cycles=1, grant_channel=0, grant_source=None):
        if grant_channel not in (0, 1):
            raise ValueError("grant channel must be 0 or 1")
        if grant_source is not None and not 0 <= grant_source <= 0x3F:
            raise ValueError("grant source out of 6-bit range")
        snapshots = []
        async with Execution(self.backend):
            for _ in range(cycles):
                grants = [None, None]
                grants[grant_channel] = grant_source
                snapshot, _ = await self._cycle(grants=grants)
                snapshots.append(snapshot)
        return snapshots

    async def ack(self, source, channel=0):
        if channel not in (0, 1):
            raise ValueError("grant channel must be 0 or 1")
        if not 0 <= source <= 0x3F:
            raise ValueError("grant source out of 6-bit range")
        async with Execution(self.backend):
            snapshot, _ = await self._cycle(grants=(
                source if channel == 0 else None,
                source if channel == 1 else None,
            ))
        ready_name = f"io_mem_grant_{channel}_ready"
        return bool(self._read(snapshot, ready_name))

    async def wait_response(self, timeout_cycles=50):
        self._require_open()
        async with Execution(self.backend):
            for _ in range(timeout_cycles):
                if self.responses:
                    return self.responses.popleft()
                await self._cycle()
        raise TimeoutError(f"no completed C response within {timeout_cycles} cycles")

    async def wait_responses(self, count, timeout_cycles=100):
        self._require_open()
        received = []
        async with Execution(self.backend):
            for _ in range(timeout_cycles):
                while self.responses and len(received) < count:
                    received.append(self.responses.popleft())
                if len(received) == count:
                    return received
                await self._cycle()
        raise TimeoutError(
            f"received {len(received)} of {count} completed C responses within {timeout_cycles} cycles"
        )

    async def finish(self, timeout_cycles=100, observe_cycles=2):
        self._require_open()
        async with Execution(self.backend):
            for _ in range(timeout_cycles):
                if not self.entries:
                    break
                await self._cycle()
            check_no_outstanding(self.checker, len(self.entries))
            for _ in range(observe_cycles):
                await self._cycle()
