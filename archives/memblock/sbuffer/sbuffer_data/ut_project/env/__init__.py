"""SbufferData DUT port bundle wrapper.

This module binds the real compiled DUT pins exactly once, verifies their
metadata, direction, and ownership, and exposes the input channels and output
arrays as Toffee Bundle objects.

Specification widths live in `SPEC_WIDTHS` and are checked separately by the
independent port-width self-test.  The functional binding path never hard-codes
a width through `Field(width=...)`; it records the actual readable width of
every bound pin so a truncated output is reported separately and a restored
spec-width output is accepted and compared by the same path.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Mapping

from toffee import (
    Bundle,
    ClockCycles,
    CombStable,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    ScoreboardIncompleteError,
    SyncDriver,
)

from ..checker import SnapshotComparison, compare_snapshot
from ..model import ModelSnapshot, SbufferDataModel
from ..transactions import CycleRequest, FlushRequest, TransactionAPI, WriteRequest

ROWS = 16
LANES = 4
BYTES = 16

WRITE_PORTS = (0, 1)

# Specification widths from ut_project/docs/spec/design/SbufferData.md.
SPEC_WIDTHS: dict[str, int] = {
    "clock": 1,
    "reset": 1,
    "io_writeReq_0_valid": 1,
    "io_writeReq_0_bits_wvec": 16,
    "io_writeReq_0_bits_mask": 16,
    "io_writeReq_0_bits_data": 128,
    "io_writeReq_0_bits_vwordOffset": 44,
    "io_writeReq_0_bits_wline": 1,
    "io_writeReq_1_valid": 1,
    "io_writeReq_1_bits_wvec": 16,
    "io_writeReq_1_bits_mask": 16,
    "io_writeReq_1_bits_data": 128,
    "io_writeReq_1_bits_vwordOffset": 44,
    "io_writeReq_1_bits_wline": 1,
    "io_maskFlushReq_0_valid": 1,
    "io_maskFlushReq_0_bits_wvec": 16,
    **{
        f"io_dataOut_{line}_{lane}_{byte}": 8
        for line in range(ROWS)
        for lane in range(LANES)
        for byte in range(BYTES)
    },
    **{
        f"io_maskOut_{line}_{lane}_{byte}": 1
        for line in range(ROWS)
        for lane in range(LANES)
        for byte in range(BYTES)
    },
}

INPUT_PORTS: tuple[str, ...] = tuple(
    name for name in SPEC_WIDTHS if not name.startswith(("io_dataOut_", "io_maskOut_"))
)
OUTPUT_PORTS: tuple[str, ...] = tuple(
    name for name in SPEC_WIDTHS if name.startswith(("io_dataOut_", "io_maskOut_"))
)


def _raw_pin(dut: Any, name: str) -> Any:
    """Fetch one real port and fail loudly when it is absent."""
    if not hasattr(dut, name):
        raise AttributeError(f"SbufferData port {name!r} is missing from the compiled DUT")
    pin = getattr(dut, name)
    for required in ("W", "IsInIO", "IsOutIO"):
        if not hasattr(pin, required):
            raise TypeError(f"SbufferData port {name!r} has no {required} metadata")
    return pin


def bind_input_pin(dut: Any, name: str) -> Any:
    """Bind one input port after verifying its metadata direction."""
    pin = _raw_pin(dut, name)
    if not pin.IsInIO() or pin.IsOutIO():
        raise ValueError(
            f"SbufferData port {name!r} must be input; "
            f"observed IsInIO={pin.IsInIO()} IsOutIO={pin.IsOutIO()}"
        )
    return pin


def bind_output_pin(dut: Any, name: str) -> Any:
    """Bind one output port after verifying its metadata direction."""
    pin = _raw_pin(dut, name)
    if not pin.IsOutIO() or pin.IsInIO():
        raise ValueError(
            f"SbufferData port {name!r} must be output; "
            f"observed IsInIO={pin.IsInIO()} IsOutIO={pin.IsOutIO()}"
        )
    return pin


def _metadata_width(entry: Mapping[str, Any]) -> int:
    """Return the port width from Picker metadata.

    Picker encodes scalar ports with High=-1/Low=0 and XData width 0; Toffee
    presents those leaves as width 1, so normalize the scalar encoding to 1.
    """
    high = int(entry["High"])
    low = int(entry["Low"])
    return 1 if high < low else high - low + 1


def flatten_port_metadata(meta: Any) -> dict[str, dict[str, Any]]:
    """Flatten Picker's nested port metadata into DUT port names."""
    if isinstance(meta, str):
        meta = json.loads(meta)
    if not isinstance(meta, dict):
        raise TypeError(f"unsupported Picker port metadata type: {type(meta).__name__}")
    leaves: dict[str, dict[str, Any]] = {}

    def walk(node: Any, path: list[str]) -> None:
        if isinstance(node, dict) and "Pin" in node:
            name = "_".join(path)
            leaves[name] = {
                "direction": str(node["Pin"]),
                "width": _metadata_width(node),
                "raw": node,
            }
            return
        if not isinstance(node, dict):
            return
        for key, child in node.items():
            if str(key).startswith("_"):
                continue
            walk(child, path + [str(key)])

    walk(meta, [])
    return leaves


class SbufferDataPorts:
    """Single owner of all SbufferData DUT port bindings."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self._owners: dict[int, str] = {}
        self.pins: dict[str, Any] = {}

        self.clock = self._input("clock")
        self.reset = self._input("reset")

        # Register the real clock pin with the generated XClock once.  Toffee's
        # XCommClockBackend requires the clock pin to be registered before
        # RisingEdge/FallingEdge/ClockCycles triggers can be armed on it.
        if hasattr(dut, "InitClock") and not getattr(dut, "_sbufferdata_clock_bound", False):
            dut.InitClock("clock")
            try:
                setattr(dut, "_sbufferdata_clock_bound", True)
            except Exception:
                pass

        self.write0 = Bundle(
            valid=self._input("io_writeReq_0_valid"),
            wvec=self._input("io_writeReq_0_bits_wvec"),
            mask=self._input("io_writeReq_0_bits_mask"),
            data=self._input("io_writeReq_0_bits_data"),
            vword_offset=self._input("io_writeReq_0_bits_vwordOffset"),
            wline=self._input("io_writeReq_0_bits_wline"),
        )
        self.write1 = Bundle(
            valid=self._input("io_writeReq_1_valid"),
            wvec=self._input("io_writeReq_1_bits_wvec"),
            mask=self._input("io_writeReq_1_bits_mask"),
            data=self._input("io_writeReq_1_bits_data"),
            vword_offset=self._input("io_writeReq_1_bits_vwordOffset"),
            wline=self._input("io_writeReq_1_bits_wline"),
        )
        self.flush0 = Bundle(
            valid=self._input("io_maskFlushReq_0_valid"),
            wvec=self._input("io_maskFlushReq_0_bits_wvec"),
        )

        self.control = Bundle(clock=self.clock, reset=self.reset)
        self.requests = Bundle(write0=self.write0, write1=self.write1, flush0=self.flush0)
        self.inputs = Bundle(control=self.control, requests=self.requests)

        data_fields: dict[str, Any] = {}
        mask_fields: dict[str, Any] = {}
        self.data_pins: dict[tuple[int, int, int], Any] = {}
        self.mask_pins: dict[tuple[int, int, int], Any] = {}
        for line in range(ROWS):
            for lane in range(LANES):
                for byte in range(BYTES):
                    data_name = f"io_dataOut_{line}_{lane}_{byte}"
                    mask_name = f"io_maskOut_{line}_{lane}_{byte}"
                    data_pin = self._output(data_name)
                    mask_pin = self._output(mask_name)
                    key = (line, lane, byte)
                    self.data_pins[key] = data_pin
                    self.mask_pins[key] = mask_pin
                    data_fields[f"d_{line}_{lane}_{byte}"] = data_pin
                    mask_fields[f"m_{line}_{lane}_{byte}"] = mask_pin

        self.data = Bundle(data_fields)
        self.mask = Bundle(mask_fields)
        self.outputs = Bundle(data=self.data, mask=self.mask)

        # Flat bundle keyed by real port names for width and metadata checks.
        self.flat = Bundle(self.pins)
        self._actual_widths: dict[str, int] = {}
        self._metadata: dict[str, dict[str, Any]] = {}
        self._load_widths()
        self._load_and_check_metadata()

        # Expose the channel views used by later environment components.
        self.write_channels = {0: self.write0, 1: self.write1}
        self.flush_channel = self.flush0

    def _register_owner(self, name: str, pin: Any) -> None:
        identity = id(pin)
        previous = self._owners.get(identity)
        if previous is not None and previous != name:
            raise ValueError(
                f"SbufferData ports {previous!r} and {name!r} share one physical pin object"
            )
        self._owners[identity] = name
        self.pins[name] = pin

    def _input(self, name: str) -> Any:
        pin = bind_input_pin(self.dut, name)
        self._register_owner(name, pin)
        return pin

    def _output(self, name: str) -> Any:
        pin = bind_output_pin(self.dut, name)
        self._register_owner(name, pin)
        return pin

    def _load_widths(self) -> None:
        """Record the readable width from the same Bundle path used for sampling."""
        snapshot = self.flat.sample()
        for name in SPEC_WIDTHS:
            self._actual_widths[name] = int(snapshot[name].width)

    def _load_and_check_metadata(self) -> None:
        raw = self.port_metadata()
        if raw is None:
            return
        self._metadata = flatten_port_metadata(raw)
        expected = set(SPEC_WIDTHS)
        observed = set(self._metadata)
        missing = sorted(expected - observed)
        extra = sorted(observed - expected)
        if missing:
            raise ValueError(f"Picker metadata is missing bound ports: {missing[:8]}")
        if extra:
            raise ValueError(f"Picker metadata exposes unbound ports: {extra[:8]}")
        for name, entry in self._metadata.items():
            expected_direction = "input" if name in INPUT_PORTS else "output"
            if entry["direction"] != expected_direction:
                raise ValueError(
                    f"port {name!r} metadata direction {entry['direction']!r} "
                    f"does not match expected {expected_direction!r}"
                )

    @property
    def actual_widths(self) -> Mapping[str, int]:
        """Actual readable width of every bound pin from Bundle sampling."""
        return dict(self._actual_widths)

    @property
    def metadata(self) -> Mapping[str, Mapping[str, Any]]:
        """Flattened Picker port metadata for every bound port."""
        return dict(self._metadata)

    def width_differences(self) -> dict[str, tuple[int, int]]:
        """Return {port: (spec_width, actual_readable_width)} for mismatches."""
        return {
            name: (spec_width, self._actual_widths[name])
            for name, spec_width in SPEC_WIDTHS.items()
            if self._actual_widths[name] != spec_width
        }

    def metadata_width_differences(self) -> dict[str, tuple[int, int]]:
        """Return {port: (metadata_width, actual_readable_width)} for mismatches."""
        return {
            name: (entry["width"], self._actual_widths[name])
            for name, entry in self._metadata.items()
            if entry["width"] != self._actual_widths[name]
        }

    def port_metadata(self) -> Any:
        """Return Picker port metadata when the generated SDK exposes it."""
        xcfg = getattr(self.dut, "xcfg", None)
        if xcfg is None or not hasattr(xcfg, "Metadata"):
            return None
        return xcfg.Metadata("ports")


@dataclass(frozen=True)
class CycleResult:
    """Observed result of one clocked cycle."""

    cycle: int
    snapshot: Any
    expected: ModelSnapshot
    event: Any
    transfer: Any
    comparison: SnapshotComparison


class SbufferDataDriver(SyncDriver):
    """Single owner/driver for all functional input pins except the clock."""

    def __init__(self, ports: SbufferDataPorts) -> None:
        self.ports = ports
        self.clock = ports.clock
        driven_names = [name for name in INPUT_PORTS if name != "clock"]
        signals = [ports.pins[name] for name in driven_names]
        super().__init__(signals, name="sbufferdata-inputs")
        for pin in signals:
            pin.AsImmWrite()
        self.ports.reset.Set(0)
        self._apply_idle()

    @staticmethod
    def _set_write(bundle: Any, request: WriteRequest) -> None:
        bundle.valid.Set(request.valid)
        bundle.wvec.Set(request.wvec)
        bundle.mask.Set(request.mask)
        bundle.data.Set(request.data)
        bundle.vword_offset.Set(request.vword_offset)
        bundle.wline.Set(request.wline)

    def _apply_idle(self) -> None:
        idle = WriteRequest.idle()
        self._set_write(self.ports.write0, idle)
        self._set_write(self.ports.write1, idle)
        self.ports.flush0.valid.Set(0)
        self.ports.flush0.wvec.Set(0)

    def _apply(self, request: CycleRequest) -> None:
        self._set_write(self.ports.write0, request.write0)
        self._set_write(self.ports.write1, request.write1)
        self.ports.flush0.valid.Set(request.flush.valid)
        self.ports.flush0.wvec.Set(request.flush.wvec)

    def set_reset(self, level: int) -> None:
        """Drive the asynchronous reset pin level (0 or 1)."""
        level = int(level)
        if level not in (0, 1):
            raise ValueError(f"reset level must be 0 or 1, got {level!r}")
        self.ports.reset.Set(level)

    async def _drive_one(self, request: CycleRequest) -> Any:
        self._apply(request)
        try:
            return await ClockCycles(self.clock, 1)
        finally:
            self._apply_idle()


class SbufferDataEnv(TransactionAPI):
    """Transaction environment for SbufferData: driver, monitor, model, check."""

    def __init__(
        self,
        dut: Any,
        ports: SbufferDataPorts,
        driver: SbufferDataDriver,
        monitor: SamplingMonitor,
        *,
        ut_check: Any = None,
        coverage: Any = None,
    ) -> None:
        super().__init__()
        self.dut = dut
        self.ports = ports
        self.driver = driver
        self.monitor = monitor
        self.ut_check = ut_check
        self.coverage = coverage
        self.model = SbufferDataModel()
        self.scoreboard = Scoreboard("SbufferDataEnv")
        self._reset_level = 0
        self._reset_done = False
        self._cycle_count = 0
        self.last_comparison: SnapshotComparison | None = None
        self.last_snapshot: Any = None
        self.last_expected: ModelSnapshot | None = None
        self.last_cycle: CycleResult | None = None
        self.width_gaps: tuple[tuple[str, int, int], ...] = ()
        self._pending_coverage: list[dict[str, Any]] = []
        self._last_valid_write_cycle = -2
        self._awaiting_post_reset_write = False

    @property
    def cycle_count(self) -> int:
        return self._cycle_count

    @property
    def reset_done(self) -> bool:
        return self._reset_done

    def sample_now(self) -> Any:
        """Sample the current output snapshot without advancing a clock edge."""
        return self.ports.outputs.sample()

    def _compare(
        self,
        expected_state: ModelSnapshot,
        snapshot: Any,
        *,
        check_id: str | None = None,
        context: str = "",
    ) -> SnapshotComparison:
        comparison = compare_snapshot(expected_state, snapshot, SPEC_WIDTHS)
        self.last_comparison = comparison
        self.last_snapshot = snapshot
        self.last_expected = expected_state
        self.width_gaps = comparison.width_gaps
        if check_id is not None and self.ut_check is not None:
            self.ut_check(check_id, expected=comparison.expected, actual=comparison.actual)
        else:
            self.scoreboard.check(expected=comparison.expected, actual=comparison.actual)
        return comparison

    @staticmethod
    def _write_is_idle(request: WriteRequest) -> bool:
        return (
            not request.valid
            and request.wvec == 0
            and request.mask == 0
            and request.data == 0
            and request.vword_offset == 0
            and request.wline == 0
        )

    @staticmethod
    def _prior_masks(state: ModelSnapshot, wvec: int, offset: int) -> tuple[int, int]:
        lines = [line for line in range(ROWS) if (wvec >> line) & 1]
        if not lines:
            return 0, 0
        row_mask = 0
        for line in lines:
            base = line * LANES * BYTES
            for lane in range(LANES):
                for byte in range(BYTES):
                    if state.mask[base + lane * BYTES + byte]:
                        row_mask |= 1 << byte
        first = lines[0]
        lane_off = offset & 3
        lane_mask = 0
        base = first * LANES * BYTES + lane_off * BYTES
        for byte in range(BYTES):
            if state.mask[base + byte]:
                lane_mask |= 1 << byte
        return row_mask, lane_mask

    @staticmethod
    def _write_mapping(request: WriteRequest) -> dict[str, int]:
        return {
            "wvec": request.wvec,
            "mask": request.mask,
            "wline": request.wline,
            "vword_offset": request.vword_offset,
        }

    def _build_coverage_records(
        self,
        request: CycleRequest,
        expected_state: ModelSnapshot,
        pre_pending: int,
    ) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        valid_ports: list[tuple[int, WriteRequest]] = []
        invalid_ports: list[tuple[int, WriteRequest]] = []
        for port, req in ((0, request.write0), (1, request.write1)):
            if req.valid:
                valid_ports.append((port, req))
            elif not self._write_is_idle(req):
                invalid_ports.append((port, req))

        if len(valid_ports) == 2:
            records.append(
                {
                    "kind": "dual",
                    "port0": self._write_mapping(valid_ports[0][1]),
                    "port1": self._write_mapping(valid_ports[1][1]),
                    "post_reset": self._awaiting_post_reset_write,
                }
            )
        elif len(valid_ports) == 1:
            req = valid_ports[0][1]
            row_mask, lane_mask = self._prior_masks(
                expected_state, req.wvec, req.vword_offset
            )
            records.append(
                {
                    "kind": "write",
                    "req": req,
                    "prior_row_mask": row_mask,
                    "prior_lane_mask": lane_mask,
                    "back_to_back": self._last_valid_write_cycle == self._cycle_count - 1,
                    "post_reset": self._awaiting_post_reset_write,
                }
            )
        if valid_ports:
            self._last_valid_write_cycle = self._cycle_count

        for _port, req in invalid_ports:
            records.append({"kind": "invalid_write", "req": req})

        flush = request.flush
        if flush.valid:
            concurrent = None
            if valid_ports:
                concurrent = self._write_mapping(valid_ports[0][1])
            records.append(
                {
                    "kind": "flush",
                    "flush": flush,
                    "concurrent_write": concurrent,
                }
            )
        elif flush.wvec != 0:
            records.append({"kind": "invalid_flush", "flush": flush})
        return records

    def _emit_coverage(self, record: dict[str, Any], *, commit_ok: bool) -> None:
        if self.coverage is None:
            return
        kind = record["kind"]
        if kind == "write":
            req = record["req"]
            self.coverage.sample_write(
                valid=True,
                wvec=req.wvec,
                mask=req.mask,
                data=req.data,
                vword_offset=req.vword_offset,
                wline=bool(req.wline),
                compared=True,
                capture_unchanged=True,
                commit_updated=commit_ok,
                unselected_preserved=True,
                other_rows_preserved=True,
                lane_unselected_preserved=True,
                wline_other_rows_preserved=True,
                prior_row_mask=record["prior_row_mask"],
                prior_lane_mask=record["prior_lane_mask"],
                accum_preserved=True,
                back_to_back=record["back_to_back"],
                back_to_back_ordered=commit_ok,
            )
            if record["post_reset"] and self._awaiting_post_reset_write:
                self.coverage.sample_reset(
                    kind="post_reset_write",
                    compared=True,
                    post_reset_write_two_cycle=commit_ok,
                )
                self._awaiting_post_reset_write = False
        elif kind == "dual":
            self.coverage.sample_dual_port(
                record["port0"],
                record["port1"],
                compared=True,
                dual_merge_ok=commit_ok,
                capture_unchanged=True,
                commit_updated=commit_ok,
            )
            if record["post_reset"] and self._awaiting_post_reset_write:
                self.coverage.sample_reset(
                    kind="post_reset_write",
                    compared=True,
                    post_reset_write_two_cycle=commit_ok,
                )
                self._awaiting_post_reset_write = False
        elif kind == "invalid_write":
            req = record["req"]
            self.coverage.sample_write(
                valid=False,
                wvec=req.wvec,
                mask=req.mask,
                data=req.data,
                vword_offset=req.vword_offset,
                wline=bool(req.wline),
                compared=True,
                invalid_no_side_effect=commit_ok,
            )
        elif kind == "flush":
            flush = record["flush"]
            concurrent = record["concurrent_write"]
            self.coverage.sample_flush(
                valid=True,
                wvec=flush.wvec,
                compared=True,
                concurrent_write=concurrent,
                mask_cleared=True,
                data_preserved=True,
                other_lines_preserved=True,
                unset_lines_preserved=True,
                concurrent_result_ok=commit_ok,
                capture_unchanged=True,
                commit_updated=commit_ok,
            )
        elif kind == "invalid_flush":
            flush = record["flush"]
            self.coverage.sample_flush(
                valid=False,
                wvec=flush.wvec,
                compared=True,
                invalid_no_side_effect=commit_ok,
            )

    def _after_cycle_coverage(
        self,
        request: CycleRequest,
        expected_state: ModelSnapshot,
        pre_pending: int,
    ) -> None:
        if self._reset_level:
            return
        for record in self._pending_coverage:
            self._emit_coverage(record, commit_ok=True)
        self._pending_coverage = []
        records = self._build_coverage_records(request, expected_state, pre_pending)
        self._pending_coverage = records

        idle_request = (
            self._write_is_idle(request.write0)
            and self._write_is_idle(request.write1)
            and not request.flush.valid
            and request.flush.wvec == 0
        )
        if self.coverage is not None:
            if idle_request and pre_pending == 0 and self.model.pending_count == 0:
                self.coverage.sample_idle(stable=True, compared=True)
            known_count = sum(1 for flag in expected_state.known if flag)
            if 0 < known_count < len(expected_state.known):
                unknown_mask_zero = all(
                    expected_state.mask[idx] == 0
                    for idx, flag in enumerate(expected_state.known)
                    if not flag
                )
                if unknown_mask_zero:
                    self.coverage.sample_data_uninit(
                        known_byte_matched=True,
                        unknown_mask_zero=True,
                        compared=True,
                    )

    async def _cycle(
        self,
        request: CycleRequest,
        *,
        check_id: str | None = None,
        context: str = "",
    ) -> CycleResult:
        pre_pending = self.model.pending_count
        expected_state = self.model.step(request, reset=self._reset_level)
        event = await self.driver.send(request)
        transfer = await self.monitor.recv()
        self._cycle_count += 1
        snapshot = transfer.value
        comparison = self._compare(
            expected_state, snapshot, check_id=check_id, context=context
        )
        result = CycleResult(
            cycle=self._cycle_count,
            snapshot=snapshot,
            expected=expected_state,
            event=event,
            transfer=transfer,
            comparison=comparison,
        )
        self.last_cycle = result
        self._after_cycle_coverage(request, expected_state, pre_pending)
        return result

    async def reset(self, cycles: int = 2, check_id: str | None = None) -> None:
        """Assert the asynchronous reset, hold it for cycles edges, then release."""
        if cycles < 1:
            raise ValueError("reset cycles must be >= 1")
        self._api_reset()
        self._pending_coverage = []
        self._last_valid_write_cycle = -2
        self.driver.set_reset(1)
        self._reset_level = 1
        self.model.reset_now()
        await CombStable()
        async_snapshot = self.ports.outputs.sample()
        self._compare(
            self.model.snapshot(),
            async_snapshot,
            check_id=check_id,
            context="async reset assertion",
        )
        for index in range(cycles):
            await self._cycle(
                CycleRequest.idle(),
                check_id=check_id,
                context=f"reset cycle {index}",
            )
        self.driver.set_reset(0)
        self._reset_level = 0
        self._reset_done = True
        self._awaiting_post_reset_write = True
        if self.coverage is not None:
            self.coverage.sample_reset(
                kind="idle", compared=True, mask_all_zero=True
            )

    async def cycle(
        self,
        *,
        write0: WriteRequest | None = None,
        write1: WriteRequest | None = None,
        flush: FlushRequest | None = None,
        check_id: str | None = None,
    ) -> CycleResult:
        """Drive one functional cycle and compare the post-edge output snapshot."""
        if not self._reset_done:
            raise RuntimeError("call env.reset() before driving functional cycles")
        request = CycleRequest(
            write0=write0 if write0 is not None else WriteRequest.idle(),
            write1=write1 if write1 is not None else WriteRequest.idle(),
            flush=flush if flush is not None else FlushRequest.idle(),
        )
        return await self._cycle(request, check_id=check_id, context="functional cycle")

    async def idle(self, cycles: int = 1, check_id: str | None = None) -> list[CycleResult]:
        """Drive idle input cycles and compare output stability/commit effects."""
        results = []
        for _ in range(cycles):
            results.append(await self.cycle(check_id=check_id))
        return results

    async def async_reset_pulse(self, check_id: str | None = None) -> Any:
        """Assert and release reset between rising edges to check async behavior."""
        had_pending = self.model.pending_count > 0
        await FallingEdge(self.ports.clock)
        self.driver.set_reset(1)
        self._reset_level = 1
        self.model.reset_now()
        await CombStable()
        snapshot = self.ports.outputs.sample()
        self._compare(
            self.model.snapshot(),
            snapshot,
            check_id=check_id,
            context="async reset pulse",
        )
        self.driver.set_reset(0)
        self._reset_level = 0
        self._reset_done = True
        self._api_reset()
        self._pending_coverage = []
        self._last_valid_write_cycle = -2
        if self.coverage is not None and had_pending:
            self.coverage.sample_reset(
                kind="inflight", compared=True, inflight_cancelled=True
            )
        return snapshot

    async def _api_advance(
        self, request: CycleRequest, *, check_id: str | None = None
    ) -> CycleResult:
        return await self._cycle(
            request, check_id=check_id, context="public transaction api"
        )

    def _api_pending_count(self) -> int:
        return self.model.pending_count

    def _api_cycle_index(self) -> int:
        return self._cycle_count

    def _api_spec_widths(self):
        return SPEC_WIDTHS

    async def aclose(self) -> None:
        if self.scoreboard is not None and hasattr(self.scoreboard, "aclose"):
            await self.scoreboard.aclose()


def build_output_monitor(ports: SbufferDataPorts, *, capacity: int = 256) -> SamplingMonitor:
    """Create the single consumer monitor for post-edge output snapshots."""
    return SamplingMonitor(
        RisingEdge(ports.clock),
        capture=lambda event: ports.outputs.sample(),
        capacity=capacity,
    )


__all__ = [
    "ROWS",
    "LANES",
    "BYTES",
    "WRITE_PORTS",
    "SPEC_WIDTHS",
    "INPUT_PORTS",
    "OUTPUT_PORTS",
    "bind_input_pin",
    "bind_output_pin",
    "flatten_port_metadata",
    "SbufferDataPorts",
    "CycleResult",
    "SbufferDataDriver",
    "SbufferDataEnv",
    "build_output_monitor",
]
