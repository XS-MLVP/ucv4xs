"""Port binding and combinational transaction environment for Arbiter3_StoreStageIO.

This module connects the verification environment to the real generated DUT
ports (ut_project/dut/Arbiter3_StoreStageIO/__init__.py) according to the
port table in docs/spec/design/Arbiter3_StoreStageIO.md.

Binding rules:
* Every spec field maps to a named real port; a missing port raises an error
  instead of being silently zero-filled.
* Direction and ownership metadata are checked on the live XData pins.
* Actual readable widths are recorded from the live binding. The independent
  port-width test uses :func:`bind_checked_widths` with the spec widths, so a
  clipped port does not block functional transactions here, while restoring a
  full-width port needs no environment change.

Evaluation rules:
* The DUT is purely combinational (no clock, no reset, no state). One
  evaluation drives both input sources, waits for CombStable, then samples
  every input and output pin from the same stable combination.
* Expected outputs come from the inferred specification rules in
  docs/spec/design/Arbiter3_StoreStageIO.md and only from the sampled input
  snapshot; actual DUT outputs are never read to build expected values.
* Functional coverage is sampled from the same immutable snapshot before any
  comparison can fail.

Public transaction API:
* ``validate_request`` rejects missing, unknown and out-of-range fields before
  any pin is driven.
* ``send_request`` drives a validated request and waits for CombStable.
* ``wait_accepted`` reports acceptance from the settled snapshot (in_0 has no
  ready pin; in_1 is accepted only on valid && ready).
* ``receive`` returns the immutable response snapshot with this sampling's
  readable widths and closes the request token; ``finish`` rejects outstanding
  tokens without mutating state.
"""

from __future__ import annotations

from collections.abc import Mapping

from toffee import Bundle, CombStable, Execution, Field

from ut_project.coverage import sample_evaluation

# ---------------------------------------------------------------------------
# Spec field tables (field suffix -> spec width), matching the real RTL ports
# ---------------------------------------------------------------------------

IN0_PAYLOAD_WIDTHS = {
    "accessType_instrType": 3,
    "accessType_isCbo": 1,
    "accessType_isCboNoZero": 1,
    "uop_exceptionVec_19": 1,
    "uop_isRVC": 1,
    "uop_ftqPtr_flag": 1,
    "uop_ftqPtr_value": 6,
    "uop_ftqOffset": 5,
    "uop_fuOpType": 12,
    "uop_robIdx_flag": 1,
    "uop_robIdx_value": 8,
    "uop_robIdx_isFormer": 1,
    "uop_sqIdx_first_flag": 1,
    "uop_sqIdx_second_flag": 1,
    "uop_sqIdx_value": 6,
    "vaddr": 50,
    "fullva": 64,
    "size": 3,
    "mask": 16,
}

IN1_PAYLOAD_WIDTHS = {
    "accessType_isCbo": 1,
    "accessType_isCboNoZero": 1,
    "uop_isRVC": 1,
    "uop_ftqPtr_flag": 1,
    "uop_ftqPtr_value": 6,
    "uop_ftqOffset": 5,
    "uop_fuOpType": 12,
    "uop_robIdx_flag": 1,
    "uop_robIdx_value": 8,
    "uop_robIdx_isFormer": 1,
    "uop_sqIdx_first_flag": 1,
    "uop_sqIdx_second_flag": 1,
    "uop_sqIdx_value": 6,
    "vaddr": 50,
    "fullva": 64,
    "size": 3,
    "mask": 16,
    "ssid": 6,
    "storeSetHit": 1,
}

OUT_PAYLOAD_WIDTHS = {
    "accessType_instrType": 3,
    "accessType_isCbo": 1,
    "accessType_isCboNoZero": 1,
    "uop_exceptionVec_19": 1,
    "uop_isRVC": 1,
    "uop_ftqPtr_flag": 1,
    "uop_ftqPtr_value": 6,
    "uop_ftqOffset": 5,
    "uop_fuOpType": 12,
    "uop_robIdx_flag": 1,
    "uop_robIdx_value": 8,
    "uop_robIdx_isFormer": 1,
    "uop_sqIdx_first_flag": 1,
    "uop_sqIdx_second_flag": 1,
    "uop_sqIdx_value": 6,
    "vaddr": 50,
    "fullva": 64,
    "size": 3,
    "mask": 16,
    "ssid": 6,
    "storeSetHit": 1,
}

# Control / handshake ports (name -> spec width, direction)
CONTROL_IN_WIDTHS = {
    "io_in_0_valid": 1,
    "io_in_1_valid": 1,
}
CONTROL_OUT_WIDTHS = {
    "io_in_1_ready": 1,
    "io_out_valid": 1,
    "io_out_bits_entrance": 4,
}

IN0_PAYLOAD_FIELDS = tuple(IN0_PAYLOAD_WIDTHS)
IN1_PAYLOAD_FIELDS = tuple(IN1_PAYLOAD_WIDTHS)
OUT_PAYLOAD_FIELDS = tuple(OUT_PAYLOAD_WIDTHS)

# Bubble default payload constants from the inferred design specification.
BUBBLE_ENTRANCE = 0x2
BUBBLE_INSTRTYPE = 0x4
BUBBLE_SIZE = 0x4
BUBBLE_MASK = 0xFFFF
ENTRANCE_IN0 = 0x1
ENTRANCE_IN1 = 0x8


class PortBindingError(RuntimeError):
    """Raised when the live DUT ports do not match the declared binding."""


class EnvironmentError_(RuntimeError):
    """Raised when the environment cannot produce a sound evaluation."""


def _in0_port(field: str) -> str:
    return "io_in_0_bits_" + field


def _in1_port(field: str) -> str:
    return "io_in_1_bits_" + field


def _out_port(field: str) -> str:
    return "io_out_bits_" + field


def _input_port_widths() -> dict[str, int]:
    table: dict[str, int] = dict(CONTROL_IN_WIDTHS)
    table.update({_in0_port(f): w for f, w in IN0_PAYLOAD_WIDTHS.items()})
    table.update({_in1_port(f): w for f, w in IN1_PAYLOAD_WIDTHS.items()})
    return table


def _output_port_widths() -> dict[str, int]:
    table: dict[str, int] = dict(CONTROL_OUT_WIDTHS)
    table.update({_out_port(f): w for f, w in OUT_PAYLOAD_WIDTHS.items()})
    return table


def input_port_widths() -> dict[str, int]:
    """Spec widths for every real input port."""
    return _input_port_widths()


def output_port_widths() -> dict[str, int]:
    """Spec widths for every real output port."""
    return _output_port_widths()


def _input_schema() -> dict:
    return {
        "in_0": {
            "valid": "io_in_0_valid",
            "bits": {f: _in0_port(f) for f in IN0_PAYLOAD_FIELDS},
        },
        "in_1": {
            "valid": "io_in_1_valid",
            "bits": {f: _in1_port(f) for f in IN1_PAYLOAD_FIELDS},
        },
    }


def _output_schema() -> dict:
    return {
        "in_1_ready": "io_in_1_ready",
        "out_valid": "io_out_valid",
        "out_bits": {
            "entrance": "io_out_bits_entrance",
            **{f: _out_port(f) for f in OUT_PAYLOAD_FIELDS},
        },
    }


def bind_checked_widths(dut) -> tuple[Bundle, Bundle]:
    """Independently bind every port with its spec width.

    Used by the port-width test: a port whose readable width differs from the
    specification raises immediately at bind time, separately from functional
    comparisons.
    """
    input_schema = {
        "in_0": {
            "valid": Field("io_in_0_valid", width=1),
            "bits": {
                f: Field(_in0_port(f), width=w)
                for f, w in IN0_PAYLOAD_WIDTHS.items()
            },
        },
        "in_1": {
            "valid": Field("io_in_1_valid", width=1),
            "bits": {
                f: Field(_in1_port(f), width=w)
                for f, w in IN1_PAYLOAD_WIDTHS.items()
            },
        },
    }
    output_schema = {
        "in_1_ready": Field("io_in_1_ready", width=1),
        "out_valid": Field("io_out_valid", width=1),
        "out_bits": {
            "entrance": Field("io_out_bits_entrance", width=4),
            **{
                f: Field(_out_port(f), width=w)
                for f, w in OUT_PAYLOAD_WIDTHS.items()
            },
        },
    }
    return Bundle.bind(dut, input_schema), Bundle.bind(dut, output_schema)


def expected_outputs_from_inputs(inputs: Mapping[str, int]) -> dict[str, int]:
    """Independent expected outputs from the inferred specification rules.

    Only the sampled input snapshot is consulted; no DUT output is read.
    Rules (design spec section 2, basis inferred):
    * io_in_1_ready = not io_in_0_valid
    * io_out_valid = io_in_0_valid or io_in_1_valid
    * entrance = 4'h1 for in_0, 4'h8 for in_1, 4'h2 for bubble
    * selected source payload passes through; fields without an input port
      synthesize 0 (ssid/storeSetHit for in_0, instrType=3'h1 and
      exceptionVec_19=0 for in_1)
    * bubble uses the generated prefetch default constants (open contract)
    """
    v0 = int(inputs["io_in_0_valid"])
    v1 = int(inputs["io_in_1_valid"])
    if v0 not in (0, 1) or v1 not in (0, 1):
        raise ValueError(f"invalid valid levels: in_0={v0}, in_1={v1}")

    expected: dict[str, int] = {
        "io_in_1_ready": 1 - v0,
        "io_out_valid": v0 | v1,
        "io_out_bits_entrance": (
            ENTRANCE_IN0 if v0 else (ENTRANCE_IN1 if v1 else BUBBLE_ENTRANCE)
        ),
    }

    if v0:
        for field in IN0_PAYLOAD_FIELDS:
            expected[_out_port(field)] = int(inputs[_in0_port(field)])
        expected[_out_port("ssid")] = 0
        expected[_out_port("storeSetHit")] = 0
    elif v1:
        for field in IN1_PAYLOAD_FIELDS:
            expected[_out_port(field)] = int(inputs[_in1_port(field)])
        expected[_out_port("accessType_instrType")] = 0x1
        expected[_out_port("uop_exceptionVec_19")] = 0
    else:
        for field in OUT_PAYLOAD_FIELDS:
            expected[_out_port(field)] = 0
        expected[_out_port("accessType_instrType")] = BUBBLE_INSTRTYPE
        expected[_out_port("size")] = BUBBLE_SIZE
        expected[_out_port("mask")] = BUBBLE_MASK

    return expected


class Acceptance:
    """Which source requests were accepted in one settled combinational evaluation."""

    __slots__ = (
        "in_0_valid",
        "in_1_valid",
        "in_1_ready",
        "in_0_accepted",
        "in_1_accepted",
    )

    def __init__(self, *, in_0_valid: int, in_1_valid: int, in_1_ready: int):
        self.in_0_valid = int(in_0_valid)
        self.in_1_valid = int(in_1_valid)
        self.in_1_ready = int(in_1_ready)
        if any(
            level not in (0, 1)
            for level in (self.in_0_valid, self.in_1_valid, self.in_1_ready)
        ):
            raise ValueError(
                "acceptance levels must be 0/1: "
                f"in_0_valid={self.in_0_valid}, in_1_valid={self.in_1_valid}, "
                f"in_1_ready={self.in_1_ready}"
            )
        # Producer A has no ready pin, so a valid request is unconditionally accepted.
        self.in_0_accepted = bool(self.in_0_valid)
        # Producer B is accepted only when valid and ready coincide.
        self.in_1_accepted = bool(self.in_1_valid and self.in_1_ready)

    @property
    def accepted_count(self) -> int:
        return int(self.in_0_accepted) + int(self.in_1_accepted)

    def as_dict(self) -> dict[str, int]:
        return {
            "in_0_valid": self.in_0_valid,
            "in_1_valid": self.in_1_valid,
            "in_1_ready": self.in_1_ready,
            "in_0_accepted": int(self.in_0_accepted),
            "in_1_accepted": int(self.in_1_accepted),
        }


class RequestToken:
    """Handle for one sent request whose response obligation is still open."""

    __slots__ = (
        "in_0",
        "in_1",
        "flat_inputs",
        "inputs",
        "outputs",
        "sampled_widths",
        "stimulus_mode",
        "acceptance",
        "_closed",
    )

    def __init__(
        self,
        *,
        in_0: Mapping,
        in_1: Mapping,
        flat_inputs: Mapping[str, int],
        inputs: Mapping[str, int],
        outputs: Mapping[str, int],
        sampled_widths: Mapping[str, int],
        stimulus_mode: str,
    ):
        self.in_0 = dict(in_0)
        self.in_1 = dict(in_1)
        self.flat_inputs = dict(flat_inputs)
        self.inputs = dict(inputs)
        self.outputs = dict(outputs)
        self.sampled_widths = dict(sampled_widths)
        self.stimulus_mode = stimulus_mode
        self.acceptance: Acceptance | None = None
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed


class Evaluation:
    """One immutable combinational evaluation snapshot."""

    def __init__(
        self,
        *,
        inputs: Mapping[str, int],
        outputs: Mapping[str, int],
        expected: Mapping[str, int],
        sampled_widths: Mapping[str, int],
        selected: str,
        stimulus_mode: str,
    ):
        self.inputs = dict(inputs)
        self.outputs = dict(outputs)
        self.expected = dict(expected)
        self.sampled_widths = dict(sampled_widths)
        self.selected = selected
        self.stimulus_mode = stimulus_mode
        self.snapshot = {**self.inputs, **self.outputs}

    def expected_view(self, fields=None) -> dict[str, int]:
        """Expected outputs masked to the readable width of this binding."""
        ports = list(self.expected) if fields is None else list(fields)
        result = {}
        for port in ports:
            mask = (1 << self.sampled_widths[port]) - 1
            result[port] = self.expected[port] & mask
        return result

    def actual_view(self, fields=None) -> dict[str, int]:
        """Actual outputs masked to the readable width of this binding."""
        ports = list(self.expected) if fields is None else list(fields)
        result = {}
        for port in ports:
            mask = (1 << self.sampled_widths[port]) - 1
            result[port] = self.outputs[port] & mask
        return result

    def width_failures(self, spec_widths: Mapping[str, int]) -> dict[str, tuple[int, int]]:
        """Return {port: (spec_width, sampled_width)} for width mismatches."""
        return {
            port: (spec, self.sampled_widths[port])
            for port, spec in spec_widths.items()
            if port in self.sampled_widths and self.sampled_widths[port] != spec
        }

    @property
    def accepted_in0(self) -> bool:
        """Producer A has no ready pin, so a valid request is always accepted."""
        return bool(self.inputs["io_in_0_valid"])

    @property
    def accepted_in1(self) -> bool:
        """Producer B is accepted only in a valid && ready combinational handshake."""
        return bool(self.inputs["io_in_1_valid"] and self.outputs["io_in_1_ready"])

    @property
    def acceptance(self) -> Acceptance:
        """Acceptance report derived from this same immutable snapshot."""
        return Acceptance(
            in_0_valid=self.inputs["io_in_0_valid"],
            in_1_valid=self.inputs["io_in_1_valid"],
            in_1_ready=self.outputs["io_in_1_ready"],
        )


def compare_outputs(evaluation: Evaluation, fields=None) -> tuple[dict[str, int], dict[str, int]]:
    """Return (expected, actual) masked to this binding's readable widths."""
    return evaluation.expected_view(fields), evaluation.actual_view(fields)


def check_outputs(ut_check, matrix_id: str, evaluation: Evaluation, fields=None):
    """Compare full expected/actual outputs through the matrix checker."""
    expected, actual = compare_outputs(evaluation, fields)
    ut_check(matrix_id, expected=expected, actual=actual)
    return expected, actual


class Arbiter3StoreStageIOEnv:
    """Own the port binding and combinational evaluation for one DUT instance."""

    def __init__(self, dut, *, ut_check=None):
        self.dut = dut
        self.ut_check = ut_check
        self._outstanding: list[RequestToken] = []
        self.input_widths = _input_port_widths()
        self.output_widths = _output_port_widths()
        self._all_port_widths = {
            **self.input_widths,
            **self.output_widths,
        }
        self._validate_ports()
        self.inputs = Bundle.bind(dut, _input_schema())
        self.outputs = Bundle.bind(dut, _output_schema())
        # Flat views keyed by exact DUT port names for same-snapshot sampling.
        self.input_bundle = Bundle.bind(
            dut, {name: name for name in self.input_widths}
        )
        self.output_bundle = Bundle.bind(
            dut, {name: name for name in self.output_widths}
        )
        self._check_ownership()
        self.actual_widths = self._record_actual_widths()
        # Combinational DUT: input pins are written immediately so the next
        # CombStable() evaluation observes the new values.
        for name in self.input_widths:
            getattr(dut, name).AsImmWrite()

    # -- binding metadata -------------------------------------------------

    def _validate_ports(self) -> None:
        """Check every spec port exists with the expected direction metadata."""
        missing = []
        wrong_direction = []
        bad_metadata = []
        for name in self.input_widths:
            pin = getattr(self.dut, name, None)
            if pin is None:
                missing.append(name)
                continue
            if not hasattr(pin, "mIOType") or not hasattr(pin, "mWidth"):
                bad_metadata.append((name, "missing mIOType/mWidth metadata"))
                continue
            if not pin.IsInIO() or pin.IsOutIO():
                wrong_direction.append((name, "expected input"))
            if getattr(pin, "mName", "") and pin.mName != name:
                bad_metadata.append((name, f"metadata name {pin.mName!r}"))
            if not isinstance(pin.mWidth, int):
                bad_metadata.append((name, f"metadata width {pin.mWidth!r}"))
        for name in self.output_widths:
            pin = getattr(self.dut, name, None)
            if pin is None:
                missing.append(name)
                continue
            if not hasattr(pin, "mIOType") or not hasattr(pin, "mWidth"):
                bad_metadata.append((name, "missing mIOType/mWidth metadata"))
                continue
            if not pin.IsOutIO() or pin.IsInIO():
                wrong_direction.append((name, "expected output"))
            if getattr(pin, "mName", "") and pin.mName != name:
                bad_metadata.append((name, f"metadata name {pin.mName!r}"))
            if not isinstance(pin.mWidth, int):
                bad_metadata.append((name, f"metadata width {pin.mWidth!r}"))
        if missing or wrong_direction or bad_metadata:
            raise PortBindingError(
                "DUT port metadata mismatch: "
                f"missing={missing}, wrong_direction={wrong_direction}, "
                f"bad_metadata={bad_metadata}"
            )

    def _check_ownership(self) -> None:
        """Reject duplicate bindings and input/output drive conflicts."""
        seen: dict[int, str] = {}
        for name in self.input_widths:
            pin = getattr(self.dut, name)
            key = id(pin)
            if key in seen:
                raise PortBindingError(
                    f"duplicate ownership: {name} and {seen[key]} share one pin"
                )
            seen[key] = name
        for name in self.output_widths:
            pin = getattr(self.dut, name)
            key = id(pin)
            if key in seen:
                raise PortBindingError(
                    f"drive conflict: output {name} and {seen[key]} share one pin"
                )
            seen[key] = name

    def _record_actual_widths(self) -> dict[str, int]:
        """Record live readable widths from sampled LogicValue leaves.

        The XData mWidth metadata encodes 1-bit pins as 0 in this generated
        package, so the readable width is taken from the bound LogicValue.
        These widths are recorded separately and never shrink spec widths.
        """
        actual = {}
        input_snapshot = self.input_bundle.sample()
        output_snapshot = self.output_bundle.sample()
        for name in self.input_widths:
            actual[name] = int(input_snapshot[name].width)
        for name in self.output_widths:
            actual[name] = int(output_snapshot[name].width)
        return actual

    def width_differences(self) -> dict[str, tuple[int, int]]:
        """Return {port: (spec_width, actual_width)} for mismatched ports."""
        return {
            name: (spec, self.actual_widths[name])
            for name, spec in self._all_port_widths.items()
            if self.actual_widths[name] != spec
        }

    # -- transaction API --------------------------------------------------

    def validate_request(self, in_0: Mapping, in_1: Mapping) -> dict[str, int]:
        """Validate complete legal requests and map them to real port names.

        Raises ValueError for a non-mapping request, missing fields, unknown
        fields, non-integer values, invalid valid levels and out-of-range field
        values. No DUT pin is touched when validation fails.
        """
        flat: dict[str, int] = {}
        sources = (
            ("in_0", in_0, IN0_PAYLOAD_WIDTHS, "io_in_0"),
            ("in_1", in_1, IN1_PAYLOAD_WIDTHS, "io_in_1"),
        )
        for source_name, request, widths, prefix in sources:
            if not isinstance(request, Mapping):
                raise ValueError(f"{source_name} request must be a mapping")
            allowed = {"valid", *widths}
            missing = sorted(allowed - set(request))
            extra = sorted(set(request) - allowed)
            if missing:
                raise ValueError(f"{source_name} missing fields: {missing}")
            if extra:
                raise ValueError(f"{source_name} unknown fields: {extra}")
            valid = request["valid"]
            if type(valid) is not int or valid not in (0, 1):
                raise ValueError(f"invalid {source_name}.valid: {valid!r}")
            flat[prefix + "_valid"] = valid
            for field, width in widths.items():
                value = request[field]
                if type(value) is not int or not 0 <= value < (1 << width):
                    raise ValueError(
                        f"invalid {source_name}.{field}: {value!r} for width {width}"
                    )
                flat[prefix + "_bits_" + field] = value
        return flat

    def _flatten_request(self, in_0: Mapping, in_1: Mapping) -> dict[str, int]:
        """Backward-compatible private alias for validate_request."""
        return self.validate_request(in_0, in_1)

    def _sample_flat_with_widths(
        self, bundle: Bundle, port_widths: Mapping[str, int]
    ) -> tuple[dict[str, int], dict[str, int]]:
        """Sample a flat bundle, recording this sampling's readable widths."""
        snapshot = bundle.sample()
        values: dict[str, int] = {}
        widths: dict[str, int] = {}
        for port in port_widths:
            leaf = snapshot[port]
            if leaf.width != self.actual_widths[port]:
                raise EnvironmentError_(
                    f"sampled width drift on {port}: "
                    f"{leaf.width} != bound {self.actual_widths[port]}"
                )
            values[port] = leaf.as_int()
            widths[port] = int(leaf.width)
        return values, widths

    def _sample_flat(self, bundle: Bundle, port_widths: Mapping[str, int]) -> dict[str, int]:
        """Sample a flat bundle and reject width drift or unknown X/Z bits."""
        values, _ = self._sample_flat_with_widths(bundle, port_widths)
        return values

    async def send_request(
        self,
        in_0: Mapping,
        in_1: Mapping,
        *,
        stimulus_mode: str = "directed",
    ) -> RequestToken:
        """Validate and drive one request, then wait for combinational settling.

        This is the "request sent" phase. Validation happens before any pin is
        touched. The settled input and output pins are captured once so that
        acceptance and response refer to the same evaluation.
        """
        from toffee import CombStable

        flat_inputs = self.validate_request(in_0, in_1)
        self.input_bundle.drive(flat_inputs)
        await CombStable()
        sampled_inputs, input_widths = self._sample_flat_with_widths(
            self.input_bundle, self.input_widths
        )
        sampled_outputs, output_widths = self._sample_flat_with_widths(
            self.output_bundle, self.output_widths
        )
        if sampled_inputs != flat_inputs:
            raise EnvironmentError_(
                "input pins did not hold the driven values after settling"
            )
        token = RequestToken(
            in_0=in_0,
            in_1=in_1,
            flat_inputs=flat_inputs,
            inputs=sampled_inputs,
            outputs=sampled_outputs,
            sampled_widths={**input_widths, **output_widths},
            stimulus_mode=stimulus_mode,
        )
        self._outstanding.append(token)
        return token

    def wait_accepted(self, token: RequestToken) -> Acceptance:
        """Report which sources were accepted in the token's settled evaluation.

        This is the "accepted" phase. Producer A has no ready pin, so any valid
        in_0 request is accepted; producer B is accepted only when
        io_in_1_valid && io_in_1_ready. Does not consume the response obligation.
        """
        self._require_open(token)
        acceptance = Acceptance(
            in_0_valid=token.inputs["io_in_0_valid"],
            in_1_valid=token.inputs["io_in_1_valid"],
            in_1_ready=token.outputs["io_in_1_ready"],
        )
        token.acceptance = acceptance
        return acceptance

    def receive(self, token: RequestToken, *, record_coverage: bool = True) -> Evaluation:
        """Return the immutable response snapshot and close the request token.

        This is the "response returned" phase. The response records this
        sampling's readable widths while the independent expected values keep
        spec precision. Coverage is sampled from the same snapshot before any
        comparison can fail.
        """
        self._require_open(token)
        expected = expected_outputs_from_inputs(token.inputs)
        if token.inputs["io_in_0_valid"]:
            selected = "in0"
        elif token.inputs["io_in_1_valid"]:
            selected = "in1"
        else:
            selected = "bubble"
        evaluation = Evaluation(
            inputs=token.inputs,
            outputs=token.outputs,
            expected=expected,
            sampled_widths=token.sampled_widths,
            selected=selected,
            stimulus_mode=token.stimulus_mode,
        )
        if token.acceptance is None:
            token.acceptance = evaluation.acceptance
        if record_coverage:
            sample_evaluation(
                evaluation.snapshot,
                expected_outputs=evaluation.expected,
                stimulus_mode=token.stimulus_mode,
            )
        self._outstanding.remove(token)
        token._closed = True
        return evaluation

    def _require_open(self, token: RequestToken) -> None:
        if not isinstance(token, RequestToken):
            raise ValueError("expected a RequestToken returned by send_request()")
        if token.closed or token not in self._outstanding:
            raise EnvironmentError_(
                "request token is already closed; call send_request() for a new transaction"
            )

    async def evaluate(
        self,
        in_0: Mapping,
        in_1: Mapping,
        *,
        stimulus_mode: str = "directed",
        record_coverage: bool = True,
    ) -> Evaluation:
        """Convenience composition of send_request, wait_accepted and receive."""
        token = await self.send_request(in_0, in_1, stimulus_mode=stimulus_mode)
        self.wait_accepted(token)
        return self.receive(token, record_coverage=record_coverage)

    def check(self, matrix_id: str, evaluation: Evaluation, fields=None):
        """Compare an evaluation against the independent model via ut_check."""
        if self.ut_check is None:
            raise EnvironmentError_("env was constructed without ut_check")
        return check_outputs(self.ut_check, matrix_id, evaluation, fields)

    async def reset(self):
        """Drive the idle input combination (no reset pin exists)."""
        from toffee import CombStable

        if self._outstanding:
            raise EnvironmentError_(
                f"{len(self._outstanding)} request(s) not completed; "
                "call receive() before reset()"
            )
        flat = {
            "io_in_0_valid": 0,
            "io_in_1_valid": 0,
        }
        for field in IN0_PAYLOAD_FIELDS:
            flat[_in0_port(field)] = 0
        for field in IN1_PAYLOAD_FIELDS:
            flat[_in1_port(field)] = 0
        self.input_bundle.drive(flat)
        await CombStable()
        return self._sample_flat(self.output_bundle, self.output_widths)

    async def finish(self, **_kwargs):
        """Verify every sent request was received; never mutates DUT state.

        This is the "finished" phase. A stateless combinational DUT has no
        hidden obligations beyond tokens that were sent but never received.
        """
        if self._outstanding:
            raise EnvironmentError_(
                f"{len(self._outstanding)} request(s) not completed; "
                "call receive() before finish()"
            )
        return None

    def sample_outputs(self):
        """Snapshot all output pins in one stable combinational observation."""
        return self.outputs.sample()
