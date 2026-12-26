"""Port wrapper and transaction environment for the Sbuffer DUT.

The wrapper separates the specification port contract (derived from
`ut_project/docs/spec/design/Sbuffer.md` section 4) from the ports actually
exported by the compiled Picker package.

* `SPEC_PORTS` records the specification name, direction and width of every
  port.  Width differences are reported through `width_report()` and are not
  used as an initialization precondition, so a trimmed output remains visible
  and the same binding path reads the restored bits when the RTL is fixed.
* Functional binding uses Toffee `Bundle.bind` on the real pins.  Missing
  fields, wrong pin directions, duplicate ownership or attempts to drive an
  output raise a clear error at construction or drive time.
* `SbufferEnv` owns the single `Execution` with `XCommClockBackend`, the
  request driver path (`drive_ready_valid`), the output sampling monitor and
  the comparison path (`ut_check` / `Scoreboard`).
"""

from contextlib import asynccontextmanager
import asyncio
from collections.abc import Mapping
import copy
from dataclasses import dataclass
import json

from toffee import (
    Bundle,
    DriveStable,
    Execution,
    FallingEdge,
    ReadyValid,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
    drive_ready_valid,
)


@dataclass(frozen=True)
class PortSpec:
    """One specification port entry."""

    field: str
    pin: str
    direction: str  # "in" or "out"
    width: int


def _make_specs():
    specs = {}

    def add(field, pin, direction, width):
        specs[field] = PortSpec(field, pin, direction, width)

    # Clock and reset.  clock is owned by XCommClockBackend, not by the
    # transaction input bundle; reset is a normal data input driven by env.
    add("clock", "clock", "in", 1)
    add("reset", "reset", "in", 1)

    # Two enqueue request ports.
    for port in (0, 1):
        base = f"io_in_req_{port}"
        add(f"in_req{port}.valid", f"{base}_valid", "in", 1)
        add(f"in_req{port}.vaddr", f"{base}_bits_vaddr", "in", 50)
        add(f"in_req{port}.data", f"{base}_bits_data", "in", 128)
        add(f"in_req{port}.mask", f"{base}_bits_mask", "in", 16)
        add(f"in_req{port}.addr", f"{base}_bits_addr", "in", 48)
        add(f"in_req{port}.wline", f"{base}_bits_wline", "in", 1)
        add(f"in_req{port}.ready", f"{base}_ready", "out", 1)

    # DCache write request and responses.
    add("dcache.req_ready", "io_dcache_req_ready", "in", 1)
    add("dcache.req_valid", "io_dcache_req_valid", "out", 1)
    add("dcache.req_vaddr", "io_dcache_req_bits_vaddr", "out", 50)
    add("dcache.req_addr", "io_dcache_req_bits_addr", "out", 48)
    add("dcache.req_data", "io_dcache_req_bits_data", "out", 512)
    add("dcache.req_mask", "io_dcache_req_bits_mask", "out", 64)
    add("dcache.req_id", "io_dcache_req_bits_id", "out", 6)
    add("dcache.hit_resp_valid", "io_dcache_main_pipe_hit_resp_valid", "in", 1)
    add("dcache.hit_resp_id", "io_dcache_main_pipe_hit_resp_bits_id", "in", 6)
    add("dcache.replay_resp_valid", "io_dcache_replay_resp_valid", "in", 1)
    add("dcache.replay_resp_id", "io_dcache_replay_resp_bits_id", "in", 6)

    # Three independent forward pipelines.
    for lane in (0, 1, 2):
        base = f"io_forward_{lane}"
        add(f"forward{lane}.s0_valid", f"{base}_s0Req_valid", "in", 1)
        add(f"forward{lane}.s0_vaddr", f"{base}_s0Req_bits_vaddr", "in", 50)
        add(f"forward{lane}.s1_paddr", f"{base}_s1Req_paddr", "in", 48)
        add(f"forward{lane}.s1_kill", f"{base}_s1Kill", "in", 1)
        add(f"forward{lane}.s2_valid", f"{base}_s2Resp_valid", "out", 1)
        for byte in range(16):
            add(
                f"forward{lane}.mask_{byte}",
                f"{base}_s2Resp_bits_forwardMask_{byte}",
                "out",
                1,
            )
        for byte in range(16):
            add(
                f"forward{lane}.data_{byte}",
                f"{base}_s2Resp_bits_forwardData_{byte}",
                "out",
                8,
            )
        add(
            f"forward{lane}.matchInvalid",
            f"{base}_s2Resp_bits_matchInvalid",
            "out",
            1,
        )

    # Parent/DCache control and empty flags.
    add("parent.sqempty", "io_sqempty", "in", 1)
    add("parent.mshr_store_empty", "io_mshr_store_empty", "in", 1)
    add("parent.flush_valid", "io_flush_valid", "in", 1)
    add("parent.flush_isCmo", "io_flush_isCmo", "in", 1)
    add("parent.flush_empty", "io_flush_empty", "out", 1)
    add("flags.sbempty", "io_sbempty", "out", 1)
    add("flags.sbFull", "io_sbFull", "out", 1)

    # Configuration inputs.
    add("cfg.sbufferTimeout", "io_csrCtrl_sbufferTimeout", "in", 22)
    add("cfg.force_write", "io_force_write", "in", 1)

    # Performance activity outputs (witness only, not a functional oracle).
    for idx in range(16):
        add(f"perf.value_{idx}", f"io_perf_{idx}_value", "out", 6)

    return specs


SPEC_PORTS = _make_specs()


# Specification widths for transactions.  Independent expectations are kept at
# these specification widths even when a live binding is narrower; the response
# record separately stores the width actually sampled on this binding.
ENQUEUE_SPEC_WIDTHS = {
    "vaddr": 50,
    "data": 128,
    "mask": 16,
    "addr": 48,
    "wline": 1,
}

RESPONSE_SPEC_WIDTHS = {
    "vaddr": 50,
    "addr": 48,
    "data": 512,
    "mask": 64,
    "id": 6,
}

INPUT_STATE_GROUPS = {
    "reset": None,
    "in_req0": ("valid", "vaddr", "data", "mask", "addr", "wline"),
    "in_req1": ("valid", "vaddr", "data", "mask", "addr", "wline"),
    "dcache": (
        "req_ready",
        "hit_resp_valid",
        "hit_resp_id",
        "replay_resp_valid",
        "replay_resp_id",
    ),
    "forward0": ("s0_valid", "s0_vaddr", "s1_paddr", "s1_kill"),
    "forward1": ("s0_valid", "s0_vaddr", "s1_paddr", "s1_kill"),
    "forward2": ("s0_valid", "s0_vaddr", "s1_paddr", "s1_kill"),
    "parent": (
        "sqempty",
        "mshr_store_empty",
        "flush_valid",
        "flush_isCmo",
    ),
    "cfg": ("sbufferTimeout", "force_write"),
}


class SbufferCompletionError(RuntimeError):
    """Raised when finish() finds unresolved or unconsumed transactions."""


@dataclass(frozen=True)
class AcceptRecord:
    """Proof that one enqueue request was accepted on a real rising edge."""

    port: int
    request: dict
    accepted: bool
    cycle: object
    event: object
    sampled_ready_width: object


@dataclass
class EnqueueOffer:
    """Handle for a request that has been issued but not yet accepted."""

    port: int
    request: dict
    task: object
    offered_cycle: int
    accepted: bool = False


@dataclass(frozen=True)
class DcacheReqResponse:
    """Sampled dcache.req fire with this binding's readable widths recorded."""

    payload: dict
    sampled_widths: dict
    spec_widths: dict
    snapshot: object
    event: object
    fire_serial: int


def _validate_unsigned_int(name, value, width):
    if not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise ValueError(
            f"{name} value {value!r} out of {width}-bit unsigned range"
        )
    return value


def validate_enqueue_request(port, request):
    """Validate one enqueue transaction without touching any physical pin.

    Unknown fields, missing fields, wrong port and out-of-range values are
    rejected before the request is offered.
    """
    if not isinstance(port, int) or isinstance(port, bool) or port not in (0, 1):
        raise ValueError(f"enqueue port must be 0 or 1, got {port!r}")
    if not isinstance(request, Mapping):
        raise TypeError("enqueue request must be a mapping of fields")
    allowed = set(ENQUEUE_SPEC_WIDTHS)
    unknown = set(request) - allowed
    if unknown:
        raise KeyError(f"unknown enqueue fields: {sorted(unknown)}")
    missing = allowed - set(request)
    if missing:
        raise KeyError(f"missing enqueue fields: {sorted(missing)}")
    validated = {}
    for field, width in ENQUEUE_SPEC_WIDTHS.items():
        validated[field] = _validate_unsigned_int(
            f"in.req[{port}].{field}", request[field], width
        )
    return validated


def _schema_for(direction):
    """Build a nested Bundle.bind schema for one direction."""
    schema = {}
    for field, spec in SPEC_PORTS.items():
        if spec.direction != direction:
            continue
        if field == "clock":
            continue  # owned by the clock backend, bound separately
        node = schema
        parts = field.split(".")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = spec.pin
    return schema


def _pin_direction(pin):
    """Return 'in' or 'out' from the real XData ownership metadata."""
    if hasattr(pin, "IsInIO") and hasattr(pin, "IsOutIO"):
        is_in = bool(pin.IsInIO())
        is_out = bool(pin.IsOutIO())
        if is_in and not is_out:
            return "in"
        if is_out and not is_in:
            return "out"
        if is_in and is_out:
            return "inout"
        return "unknown"
    return None


class SbufferPorts:
    """Bind and validate every Sbuffer port on one real DUT instance."""

    def __init__(self, dut):
        self.dut = dut
        self.clock = None
        self.inputs = None
        self.outputs = None
        self.metadata_summary = None
        self._validate_contract()
        # Clocked Picker inputs are written in the falling drive window.  Use
        # immediate writes so the value is visible to the DUT at the next
        # rising edge (and asynchronous reset asserts immediately).
        for field, spec in SPEC_PORTS.items():
            if spec.direction == "in" and spec.pin != "clock":
                getattr(dut, spec.pin).AsImmWrite()
        self.inputs = Bundle.bind(dut, _schema_for("in"))
        self.outputs = Bundle.bind(dut, _schema_for("out"))
        self.metadata_summary = self._read_xcfg_metadata()
        self._actual_widths = self._probe_actual_widths()

    def _validate_contract(self):
        pins = {}
        for field, spec in SPEC_PORTS.items():
            pin = getattr(self.dut, spec.pin, None)
            if pin is None:
                raise AttributeError(
                    f"missing DUT port {spec.pin!r} for field {field!r}"
                )
            if spec.pin in pins:
                raise ValueError(
                    f"duplicate ownership of DUT port {spec.pin!r}: "
                    f"{pins[spec.pin]} and {field}"
                )
            pins[spec.pin] = field
            actual_dir = _pin_direction(pin)
            if actual_dir is not None and actual_dir != spec.direction:
                raise ValueError(
                    f"port {spec.pin!r} for field {field!r} has actual "
                    f"direction {actual_dir!r}, specification requires "
                    f"{spec.direction!r}"
                )
        if SPEC_PORTS["clock"].pin != "clock":
            raise ValueError("clock must bind to the real clock pin")

    def _read_xcfg_metadata(self):
        """Read optional Picker port metadata; tolerate SDK shape changes."""
        try:
            raw = self.dut.xcfg.Metadata("ports")
        except Exception:
            return None
        if isinstance(raw, (bytes, bytearray)):
            raw = raw.decode("utf-8", errors="replace")
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except Exception:
                return {"format": "text", "length": len(raw)}
            return parsed
        return raw

    def _probe_actual_widths(self):
        """Read actual bound widths from live signals without constraining init."""
        widths = {}
        for field, spec in SPEC_PORTS.items():
            pin = getattr(self.dut, spec.pin)
            raw_width = getattr(pin, "mWidth", None)
            if raw_width is None:
                actual = None
            else:
                # Picker represents a one-bit XData with constructor size 0.
                actual = 1 if raw_width == 0 else int(raw_width)
            widths[field] = actual
        return widths

    def width_report(self):
        """Return specification-vs-actual width differences, if any."""
        mismatches = []
        for field, spec in SPEC_PORTS.items():
            actual = self._actual_widths.get(field)
            if actual is None or actual != spec.width:
                mismatches.append(
                    {
                        "field": field,
                        "pin": spec.pin,
                        "expected_width": spec.width,
                        "actual_width": actual,
                    }
                )
        return mismatches

    def check_widths(self, check=None):
        """Report width mismatches separately from functional comparisons."""
        mismatches = self.width_report()
        if check is not None:
            check("M-PORT-WIDTH", expected=[], actual=mismatches)
        return mismatches

    def drive_inputs(self, values):
        """Drive one complete input transaction with full validation.

        Unknown groups/fields, missing groups/fields, the clock field and
        out-of-range values are rejected before any pin is written.
        """
        if not isinstance(values, Mapping):
            raise TypeError("drive_inputs expects a mapping of input fields")
        if "clock" in values:
            raise ValueError("clock is owned by the clock backend")
        schema = _schema_for("in")
        unknown = set(values) - set(schema)
        if unknown:
            raise KeyError(f"unknown input bundle fields: {sorted(unknown)}")
        missing_groups = set(schema) - set(values)
        if missing_groups:
            raise KeyError(f"missing input bundle fields: {sorted(missing_groups)}")
        for group, group_fields in schema.items():
            value = values[group]
            if group == "reset":
                _validate_unsigned_int("reset", value, 1)
                continue
            if not isinstance(value, Mapping):
                raise TypeError(
                    f"input bundle group {group!r} must be a mapping"
                )
            allowed_fields = set(group_fields)
            unknown_fields = set(value) - allowed_fields
            if unknown_fields:
                raise KeyError(
                    f"unknown input fields in {group!r}: {sorted(unknown_fields)}"
                )
            missing_fields = allowed_fields - set(value)
            if missing_fields:
                raise KeyError(
                    f"missing input fields in {group!r}: {sorted(missing_fields)}"
                )
            for field, field_value in value.items():
                spec = SPEC_PORTS[f"{group}.{field}"]
                _validate_unsigned_int(
                    f"{group}.{field}", field_value, spec.width
                )
        self.inputs.drive(values)

    def sample_outputs(self):
        """Capture one immutable snapshot of all output ports."""
        return self.outputs.sample()


def _get_leaf(snapshot, *path):
    node = snapshot
    for key in path:
        try:
            node = node[key]
        except (KeyError, TypeError):
            node = getattr(node, key)
    return node


def _leaf_int(snapshot, *path):
    return _get_leaf(snapshot, *path).as_int()


class SbufferChecker:
    """Independent field comparison with explicit readable-width handling."""

    def __init__(self, ut_check=None):
        self.ut_check = ut_check
        self.scoreboard = Scoreboard("sbuffer")
        self.missing_widths = []

    def compare(self, expected, actual, matrix_id=None):
        """Compare full readable values; matrix id associates ut_check."""
        if matrix_id is not None and self.ut_check is not None:
            return self.ut_check(matrix_id, expected=expected, actual=actual)
        return self.scoreboard.check(expected=expected, actual=actual)

    def check_widths(self, width_report):
        """Width mismatches are reported separately, never silently zeroed."""
        return self.scoreboard.check(expected=[], actual=list(width_report))

    def _readable_pair(self, expected, leaf, spec_width, field):
        """Return (expected_readable, actual_int, missing_bits) for one leaf."""
        actual_width = getattr(leaf, "width", None)
        if actual_width is None:
            actual_width = spec_width
        actual_int = leaf.as_int() if hasattr(leaf, "as_int") else int(leaf)
        if actual_width >= spec_width:
            return expected, actual_int, []
        mask = (1 << actual_width) - 1
        missing = (actual_width, spec_width)
        self.missing_widths.append(
            {
                "field": field,
                "expected_width": spec_width,
                "actual_width": actual_width,
                "missing_bits": list(missing),
            }
        )
        return expected & mask, actual_int & mask, [missing]

    def check_dcache_req(self, snapshot, expected, matrix_id=None):
        """Compare readable dcache.req fields; report trimmed bits separately.

        Only data bytes whose expected mask bit is 1 are compared.  Bytes
        outside the model's valid mask are uninitialized/residual and are not
        part of the contract.
        """
        specs = {
            "vaddr": 50,
            "addr": 48,
            "data": 512,
            "mask": 64,
            "id": 6,
        }
        exp_out = {}
        act_out = {}
        for field, width in specs.items():
            key = f"dcache.req_{field}"
            leaf = _get_leaf(snapshot, "dcache", f"req_{field}")
            exp_val, act_val, _ = self._readable_pair(
                int(expected[field]), leaf, width, key
            )
            if field == "data":
                # Restrict data comparison to bytes selected by the expected
                # byte mask and readable on this binding.
                actual_width = getattr(leaf, "width", None) or width
                readable_bytes = min(64, max(0, actual_width) // 8)
                data_mask = 0
                exp_mask = int(expected["mask"])
                for byte in range(readable_bytes):
                    if (exp_mask >> byte) & 1:
                        data_mask |= 0xFF << (8 * byte)
                exp_val &= data_mask
                act_val &= data_mask
            exp_out[key] = exp_val
            act_out[key] = act_val
        return self.compare(exp_out, act_out, matrix_id)

    def check_flags(self, snapshot, expected, matrix_id=None):
        actual = {
            "flags.sbempty": _leaf_int(snapshot, "flags", "sbempty"),
            "flags.sbFull": _leaf_int(snapshot, "flags", "sbFull"),
            "parent.flush_empty": _leaf_int(snapshot, "parent", "flush_empty"),
        }
        exp = {
            "flags.sbempty": int(expected["sbempty"]),
            "flags.sbFull": int(expected["sbFull"]),
            "parent.flush_empty": int(expected["flush_empty"]),
        }
        return self.compare(exp, actual, matrix_id)

    def check_forward(self, snapshot, lane, expected, matrix_id=None):
        mask = 0
        data = 0
        for byte in range(16):
            mask |= _leaf_int(snapshot, f"forward{lane}", f"mask_{byte}") << byte
            data |= (
                _leaf_int(snapshot, f"forward{lane}", f"data_{byte}") << (8 * byte)
            )
        actual = {
            "valid": _leaf_int(snapshot, f"forward{lane}", "s2_valid"),
            "mask": mask,
            "data": data,
            "matchInvalid": _leaf_int(
                snapshot, f"forward{lane}", "matchInvalid"
            ),
        }
        exp = {"valid": expected["valid"]}
        if expected["valid"]:
            exp["mask"] = int(expected["mask"])
            exp["matchInvalid"] = int(expected.get("matchInvalid", 0))
            # Only compare data bytes selected by the mask; others are don't care.
            exp_data = int(expected.get("data", 0))
            act_data = 0
            exp_masked = 0
            for byte in range(16):
                if (exp["mask"] >> byte) & 1:
                    exp_masked |= ((exp_data >> (8 * byte)) & 0xFF) << (8 * byte)
                    act_data |= ((data >> (8 * byte)) & 0xFF) << (8 * byte)
            exp["data"] = exp_masked
            actual["data"] = act_data
        else:
            exp["mask"] = 0
            exp["matchInvalid"] = int(expected.get("matchInvalid", 0))
            actual.pop("data", None)
        return self.compare(exp, actual, matrix_id)


class SbufferEnv(SbufferPorts):
    """Single-Execution transaction environment for one Sbuffer DUT."""

    def __init__(self, dut, ut_check=None):
        super().__init__(dut)
        self.ut_check = ut_check
        self.checker = SbufferChecker(ut_check=ut_check)
        self.backend = None
        self.execution = None
        self.cycle_count = 0
        self.last_cycle = None
        self._fire_serial = 0
        self._delivered_fires = 0
        self._open_offers = []
        self._accepted_enqueues = []
        self._state = {
            "reset": 0,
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
            "forward0": {
                "s0_valid": 0,
                "s0_vaddr": 0,
                "s1_paddr": 0,
                "s1_kill": 0,
            },
            "forward1": {
                "s0_valid": 0,
                "s0_vaddr": 0,
                "s1_paddr": 0,
                "s1_kill": 0,
            },
            "forward2": {
                "s0_valid": 0,
                "s0_vaddr": 0,
                "s1_paddr": 0,
                "s1_kill": 0,
            },
            "parent": {
                "sqempty": 1,
                "mshr_store_empty": 1,
                "flush_valid": 0,
                "flush_isCmo": 0,
            },
            "cfg": {
                "sbufferTimeout": (1 << 22) - 1,
                "force_write": 0,
            },
        }
        self._enqueue_payload = {}
        self._enqueue_valid = {}
        self._enqueue_ready = {}
        for port in (0, 1):
            req = getattr(self.inputs, f"in_req{port}")
            self._enqueue_valid[port] = req.valid
            self._enqueue_payload[port] = Bundle(
                vaddr=req.vaddr,
                data=req.data,
                mask=req.mask,
                addr=req.addr,
                wline=req.wline,
            )
            self._enqueue_ready[port] = getattr(self.outputs, f"in_req{port}").ready
        self.dcache_payload = Bundle(
            vaddr=self.outputs.dcache.req_vaddr,
            addr=self.outputs.dcache.req_addr,
            data=self.outputs.dcache.req_data,
            mask=self.outputs.dcache.req_mask,
            id=self.outputs.dcache.req_id,
        )
        self.req_interface = ReadyValid(
            clock=self.dut.clock,
            valid=self.outputs.dcache.req_valid,
            ready=self.inputs.dcache.req_ready,
            bits=self.dcache_payload,
            name="dcache_req",
        )
        self.req_monitor = SamplingMonitor(
            self.req_interface.fire,
            capture=self._capture_dcache_req,
            delivery="lossless",
            capacity=256,
        )

    def _sampled_width(self, payload, field, spec_width):
        """Read the width actually bound for one sampled response field."""
        leaf = None
        if payload is not None:
            try:
                leaf = payload[field]
            except (KeyError, TypeError, IndexError):
                leaf = getattr(payload, field, None)
        if leaf is not None:
            for attr in ("width", "mWidth", "m_width"):
                value = getattr(leaf, attr, None)
                if isinstance(value, int) and not isinstance(value, bool):
                    return value or (1 if spec_width == 1 else 0)
        actual = self._actual_widths.get(f"dcache.req_{field}")
        return actual if actual is not None else spec_width

    def _capture_dcache_req(self, event):
        payload = self.dcache_payload.sample()
        snapshot = self.outputs.sample()
        self._fire_serial += 1
        sampled_widths = {
            field: self._sampled_width(payload, field, width)
            for field, width in RESPONSE_SPEC_WIDTHS.items()
        }
        return {
            "event": event,
            "payload": payload,
            "snapshot": snapshot,
            "sampled_widths": sampled_widths,
            "spec_widths": dict(RESPONSE_SPEC_WIDTHS),
            "fire_serial": self._fire_serial,
        }

    @asynccontextmanager
    async def session(self):
        """Own one Execution and backend; release in Execution->Backend order."""
        backend = XCommClockBackend(self.dut.GetXClock())
        self.backend = backend
        try:
            async with Execution(
                backend, monitors=[self.req_monitor]
            ) as execution:
                self.execution = execution
                self.inputs.drive(self._state)
                yield self
        finally:
            self.execution = None
            backend.close()
            self.backend = None

    def _validate_updates(self, updates):
        """Validate partial input updates: unknown fields and ranges."""
        if not isinstance(updates, Mapping):
            raise TypeError("input updates must be a mapping")
        for group, value in updates.items():
            if group not in self._state:
                raise KeyError(f"unknown input state group: {group!r}")
            if group == "reset":
                if isinstance(value, Mapping):
                    raise TypeError("reset input must be a scalar 0/1 value")
                _validate_unsigned_int("reset", value, 1)
                continue
            if not isinstance(value, Mapping):
                raise TypeError(
                    f"input state group {group!r} must be a mapping"
                )
            for subkey, subvalue in value.items():
                if subkey not in self._state[group]:
                    raise KeyError(f"unknown input field {group}.{subkey}")
                spec = SPEC_PORTS.get(f"{group}.{subkey}")
                if spec is None or spec.direction != "in":
                    raise KeyError(
                        f"input field {group}.{subkey} has no input port contract"
                    )
                _validate_unsigned_int(
                    f"{group}.{subkey}", subvalue, spec.width
                )

    def _merge_state(self, updates):
        if not updates:
            return
        self._validate_updates(updates)
        for key, value in updates.items():
            if isinstance(value, Mapping):
                for subkey, subvalue in value.items():
                    self._state[key][subkey] = subvalue
            else:
                self._state[key] = value

    async def cycle(self, updates=None):
        """Drive inputs in the falling window, take one rising edge, sample."""
        await FallingEdge(self.dut.clock)
        self._merge_state(updates)
        self.inputs.drive(self._state)
        await DriveStable(self.dut.clock)
        pre_snapshot = self.outputs.sample()
        await RisingEdge(self.dut.clock)
        snapshot = self.outputs.sample()
        self.cycle_count += 1
        self.last_cycle = {
            "cycle": self.cycle_count,
            "pre_outputs": pre_snapshot,
            "outputs": snapshot,
            "inputs": copy.deepcopy(self._state),
        }
        return self.last_cycle

    async def reset(self, cycles=2):
        """Assert asynchronous reset high, then release and settle one edge."""
        await FallingEdge(self.dut.clock)
        self._merge_state({"reset": 1})
        self.inputs.drive(self._state)
        await RisingEdge(self.dut.clock)
        for _ in range(max(0, cycles - 1)):
            await RisingEdge(self.dut.clock)
        await FallingEdge(self.dut.clock)
        self._merge_state({"reset": 0})
        self.inputs.drive(self._state)
        await RisingEdge(self.dut.clock)
        snapshot = self.outputs.sample()
        self.cycle_count += 1
        self.last_cycle = {
            "cycle": self.cycle_count,
            "outputs": snapshot,
            "inputs": copy.deepcopy(self._state),
        }
        return snapshot

    async def _send_enqueue_internal(self, port, request):
        """Drive one validated enqueue request until the acceptance edge."""
        payload = dict(request)
        payload_bundle = self._enqueue_payload[port]
        self._state[f"in_req{port}"].update(payload)
        self._state[f"in_req{port}"]["valid"] = 1
        try:
            event = await drive_ready_valid(
                self.dut.clock,
                self._enqueue_valid[port],
                self._enqueue_ready[port],
                lambda: payload_bundle.drive(payload),
                bits=payload_bundle,
            )
        except BaseException:
            self._state[f"in_req{port}"]["valid"] = 0
            raise
        self._state[f"in_req{port}"]["valid"] = 0
        record = AcceptRecord(
            port=port,
            request=payload,
            accepted=True,
            cycle=getattr(event, "tick", None),
            event=event,
            sampled_ready_width=self._actual_widths.get(
                f"in_req{port}.ready"
            ),
        )
        self._accepted_enqueues.append(record)
        return record

    def _build_enqueue_request(self, port, fields):
        if not isinstance(fields, Mapping):
            raise TypeError("enqueue request fields must be a mapping")
        unknown = set(fields) - set(ENQUEUE_SPEC_WIDTHS)
        if unknown:
            raise KeyError(f"unknown enqueue fields: {sorted(unknown)}")
        missing = set(ENQUEUE_SPEC_WIDTHS) - set(fields)
        if missing:
            raise KeyError(f"missing enqueue fields: {sorted(missing)}")
        return validate_enqueue_request(port, dict(fields))

    async def offer_enqueue(
        self,
        port,
        *,
        vaddr,
        data,
        mask,
        addr,
        wline=0,
    ):
        """Issue an enqueue request without waiting for its acceptance.

        The returned EnqueueOffer proves only that the request was issued.
        Acceptance is reported separately by wait_enqueue_accepted(), response
        arrival by receive_dcache_req(), and completion by finish().
        """
        request = self._build_enqueue_request(
            port,
            {
                "vaddr": vaddr,
                "data": data,
                "mask": mask,
                "addr": addr,
                "wline": wline,
            },
        )
        task = asyncio.create_task(
            self._send_enqueue_internal(port, request)
        )
        offer = EnqueueOffer(
            port=port,
            request=request,
            task=task,
            offered_cycle=self.cycle_count,
        )
        self._open_offers.append(offer)
        await asyncio.sleep(0)
        return offer

    async def wait_enqueue_accepted(self, offer, *, timeout_seconds=None):
        """Wait for one issued offer to be accepted by the real DUT."""
        if not isinstance(offer, EnqueueOffer):
            raise TypeError("wait_enqueue_accepted expects an EnqueueOffer")
        if timeout_seconds is not None:
            if not isinstance(timeout_seconds, (int, float)):
                raise TypeError("timeout_seconds must be a number")
            if timeout_seconds <= 0:
                raise ValueError("timeout_seconds must be positive")
        try:
            if timeout_seconds is None:
                record = await offer.task
            else:
                record = await asyncio.wait_for(
                    offer.task, timeout=timeout_seconds
                )
        except asyncio.TimeoutError:
            offer.task.cancel()
            try:
                await offer.task
            except (asyncio.CancelledError, Exception):
                pass
            if offer in self._open_offers:
                self._open_offers.remove(offer)
            raise TimeoutError(
                f"enqueue offer on port {offer.port} was not accepted within "
                f"{timeout_seconds}s"
            )
        offer.accepted = True
        if offer in self._open_offers:
            self._open_offers.remove(offer)
        return record

    async def send_enqueue(
        self,
        port,
        *,
        vaddr,
        data,
        mask,
        addr,
        wline=0,
        timeout_seconds=None,
    ):
        """Issue an enqueue request and wait for its real acceptance edge.

        Acceptance is not the response: the dcache.req response is returned
        separately by receive_dcache_req(), and finish() checks conservation.
        """
        request = self._build_enqueue_request(
            port,
            {
                "vaddr": vaddr,
                "data": data,
                "mask": mask,
                "addr": addr,
                "wline": wline,
            },
        )
        if timeout_seconds is not None:
            if not isinstance(timeout_seconds, (int, float)):
                raise TypeError("timeout_seconds must be a number")
            if timeout_seconds <= 0:
                raise ValueError("timeout_seconds must be positive")
            return await asyncio.wait_for(
                self._send_enqueue_internal(port, request),
                timeout=timeout_seconds,
            )
        return await self._send_enqueue_internal(port, request)

    async def send_enqueue_pair(self, req0, req1):
        """Offer both enqueue ports on the same drive window."""
        request0 = self._build_enqueue_request(0, req0)
        request1 = self._build_enqueue_request(1, req1)
        return await asyncio.gather(
            self._send_enqueue_internal(0, request0),
            self._send_enqueue_internal(1, request1),
        )

    async def pulse_hit_resp(self, row_id):
        """Drive main_pipe_hit_resp for one cycle; id[5:4] must be zero."""
        _validate_unsigned_int("hit_resp_id", row_id, 4)
        rec = await self.cycle(
            {"dcache": {"hit_resp_valid": 1, "hit_resp_id": row_id}}
        )
        # Leave the next driven cycle idle without hiding this sampled edge.
        self._state["dcache"]["hit_resp_valid"] = 0
        self._state["dcache"]["hit_resp_id"] = 0
        return rec

    async def pulse_replay_resp(self, row_id):
        """Drive replay_resp for one cycle; id[5:4] must be zero."""
        _validate_unsigned_int("replay_resp_id", row_id, 4)
        rec = await self.cycle(
            {"dcache": {"replay_resp_valid": 1, "replay_resp_id": row_id}}
        )
        self._state["dcache"]["replay_resp_valid"] = 0
        self._state["dcache"]["replay_resp_id"] = 0
        return rec

    async def pulse_flush(self, is_cmo=0, cycles=1):
        """Drive flush.valid for the requested number of cycles."""
        _validate_unsigned_int("flush_isCmo", is_cmo, 1)
        if not isinstance(cycles, int) or isinstance(cycles, bool) or cycles < 1:
            raise ValueError(f"flush pulse cycles must be a positive int: {cycles!r}")
        rec = None
        for _ in range(cycles):
            rec = await self.cycle(
                {
                    "parent": {
                        "flush_valid": 1,
                        "flush_isCmo": int(bool(is_cmo)),
                    }
                }
            )
        await self.cycle({"parent": {"flush_valid": 0}})
        return rec

    async def drive_forward(
        self,
        lane,
        *,
        s0_vaddr,
        s1_paddr,
        s1_kill=0,
        s0_valid=1,
    ):
        """Drive one forward pipeline stage (s0 then s1 on next cycle)."""
        if not isinstance(lane, int) or isinstance(lane, bool) or lane not in (0, 1, 2):
            raise ValueError(f"invalid forward lane {lane!r}")
        _validate_unsigned_int("forward.s0_vaddr", s0_vaddr, 50)
        _validate_unsigned_int("forward.s1_paddr", s1_paddr, 48)
        _validate_unsigned_int("forward.s1_kill", s1_kill, 1)
        _validate_unsigned_int("forward.s0_valid", s0_valid, 1)
        group = f"forward{lane}"
        rec0 = await self.cycle(
            {
                group: {
                    "s0_valid": int(bool(s0_valid)),
                    "s0_vaddr": s0_vaddr,
                    "s1_paddr": 0,
                    "s1_kill": 0,
                }
            }
        )
        rec1 = await self.cycle(
            {
                group: {
                    "s0_valid": 0,
                    "s0_vaddr": 0,
                    "s1_paddr": s1_paddr,
                    "s1_kill": int(bool(s1_kill)),
                }
            }
        )
        self._state[group].update(
            {"s0_valid": 0, "s0_vaddr": 0, "s1_paddr": 0, "s1_kill": 0}
        )
        return rec0, rec1

    async def wait_dcache_req(self, timeout_seconds=5.0):
        """Return the next observed dcache.req fire record."""
        if not isinstance(timeout_seconds, (int, float)):
            raise TypeError("timeout_seconds must be a number")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        transfer = await asyncio.wait_for(
            self.req_monitor.recv(), timeout=timeout_seconds
        )
        self._delivered_fires += 1
        return transfer.value

    async def receive_dcache_req(self, timeout_seconds=5.0):
        """Return the next dcache.req response with sampled width metadata.

        The response belongs to the next real fire; it is not fabricated from
        a timeout or from resetting state.
        """
        capture = await self.wait_dcache_req(timeout_seconds=timeout_seconds)
        payload_snapshot = capture["payload"]
        payload = {
            field: _leaf_int(payload_snapshot, field)
            for field in RESPONSE_SPEC_WIDTHS
        }
        return DcacheReqResponse(
            payload=payload,
            sampled_widths=dict(capture["sampled_widths"]),
            spec_widths=dict(capture.get("spec_widths", RESPONSE_SPEC_WIDTHS)),
            snapshot=capture["snapshot"],
            event=capture["event"],
            fire_serial=capture.get("fire_serial", self._delivered_fires),
        )

    def check_response(self, response, expected, matrix_id=None):
        """Compare one response against a spec-precision independent expected.

        The expected mapping must cover every response field and stay within
        the specification bit widths; narrower sampled widths are reported by
        the checker instead of shrinking the expected range.
        """
        if not isinstance(response, DcacheReqResponse):
            raise TypeError("check_response expects a DcacheReqResponse")
        if not isinstance(expected, Mapping):
            raise TypeError("expected response must be a mapping of fields")
        allowed = set(RESPONSE_SPEC_WIDTHS)
        unknown = set(expected) - allowed
        if unknown:
            raise KeyError(f"unknown response fields: {sorted(unknown)}")
        missing = allowed - set(expected)
        if missing:
            raise KeyError(f"missing response fields: {sorted(missing)}")
        for field, width in RESPONSE_SPEC_WIDTHS.items():
            _validate_unsigned_int(
                f"expected.{field}", expected[field], width
            )
        return self.checker.check_dcache_req(
            response.snapshot, dict(expected), matrix_id
        )

    def read_flags(self, snapshot=None):
        """Read the three registered empty/full flags from a snapshot."""
        if snapshot is None:
            snapshot = self.outputs.sample()
        return {
            "sbempty": _leaf_int(snapshot, "flags", "sbempty"),
            "sbFull": _leaf_int(snapshot, "flags", "sbFull"),
            "flush_empty": _leaf_int(snapshot, "parent", "flush_empty"),
        }

    def read_port_ready(self, snapshot, port):
        """Read one enqueue port ready output from a snapshot."""
        if port not in (0, 1):
            raise ValueError(f"port must be 0 or 1, got {port!r}")
        return _leaf_int(snapshot, f"in_req{port}", "ready")

    def read_dcache_req(self, snapshot=None):
        """Read all dcache.req payload fields from a snapshot."""
        if snapshot is None:
            snapshot = self.outputs.sample()
        return {
            field: _leaf_int(snapshot, "dcache", f"req_{field}")
            for field in RESPONSE_SPEC_WIDTHS
        }

    def read_dcache_valid(self, snapshot=None):
        """Read dcache.req valid from a snapshot."""
        if snapshot is None:
            snapshot = self.outputs.sample()
        return _leaf_int(snapshot, "dcache", "req_valid")

    def read_forward(self, snapshot, lane):
        """Read one forward lane response from a snapshot."""
        if lane not in (0, 1, 2):
            raise ValueError(f"invalid forward lane {lane!r}")
        mask = 0
        data = 0
        for byte in range(16):
            mask |= _leaf_int(snapshot, f"forward{lane}", f"mask_{byte}") << byte
            data |= (
                _leaf_int(snapshot, f"forward{lane}", f"data_{byte}")
                << (8 * byte)
            )
        return {
            "valid": _leaf_int(snapshot, f"forward{lane}", "s2_valid"),
            "mask": mask,
            "data": data,
            "matchInvalid": _leaf_int(
                snapshot, f"forward{lane}", "matchInvalid"
            ),
        }

    async def finish(self, timeout_cycles=0, observe_cycles=0, expected_pending=0):
        """Observe the requested tail window and verify transaction conservation.

        No response is invented and no reset is issued to clear obligations.
        Pending dcache.req fires that were not consumed must be requested
        explicitly through expected_pending.
        """
        for name, value in (
            ("timeout_cycles", timeout_cycles),
            ("observe_cycles", observe_cycles),
            ("expected_pending", expected_pending),
        ):
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"{name} must be a non-negative int: {value!r}")
        if self._open_offers:
            raise SbufferCompletionError(
                f"finish() with {len(self._open_offers)} unaccepted offer(s)"
            )
        for _ in range(observe_cycles):
            await self.cycle()
        pending = self._fire_serial - self._delivered_fires
        if pending != expected_pending:
            raise SbufferCompletionError(
                "dcache.req response conservation violated: "
                f"observed={self._fire_serial}, "
                f"delivered={self._delivered_fires}, "
                f"pending={pending}, expected_pending={expected_pending}"
            )
        return self.last_cycle

    def sample(self):
        """Live immutable snapshot of all outputs (use at contract phase)."""
        return self.outputs.sample()

    def check(self, expected, actual, matrix_id=None):
        return self.checker.compare(expected, actual, matrix_id)
