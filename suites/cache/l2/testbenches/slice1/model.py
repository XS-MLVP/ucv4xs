"""Independent protocol-history oracle for the staged slice1 DUT.

The model owns obligations created only by accepted A-channel requests.  A D
response is checked against the specification-width interface and against the
``source`` identity recorded at acceptance.  Exact opcode, param, sink, data,
and corrupt semantics remain open in the derived specification, so this model
does not invent them from the RTL or from observed outputs.

Granularity is one real A or D handshake.  No fixed latency is assumed.  When
multiple requests from the same source are outstanding, their responses are
counted per source but are not attributed to a particular request because the
D interface exposes no address or transaction identifier.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping, Protocol


REQUEST_SPEC_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "opcode": 4,
        "param": 3,
        "size": 3,
        "source": 8,
        "address": 48,
        "req_source": 5,
        "alias": 2,
        "vaddr": 44,
        "need_hint": 1,
        "corrupt": 1,
    }
)

RESPONSE_SPEC_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "opcode": 4,
        "param": 2,
        "source": 8,
        "sink": 8,
        "denied": 1,
        "echo_is_keyword": 1,
        "data": 256,
        "corrupt": 1,
    }
)
RESPONSE_FIELDS = tuple(RESPONSE_SPEC_WIDTHS)


class RequestLike(Protocol):
    """Shape required from an accepted logical A request."""

    opcode: int
    param: int
    size: int
    source: int
    address: int
    req_source: int
    alias: int
    vaddr: int
    need_hint: int
    corrupt: int


class ResponseLike(Protocol):
    """Shape required from an observed D response snapshot."""

    opcode: int
    param: int
    source: int
    sink: int
    denied: int
    echo_is_keyword: int
    data: int
    corrupt: int
    sampled_widths: Mapping[str, int]


class ExpectationLike(Protocol):
    """Shape required from a caller-supplied independent expectation."""

    fields: Mapping[str, int]


class ModelViolationCode(str, Enum):
    """Stable identifiers for independent protocol-model failures."""

    WIDTH_MISMATCH = "M-RESPONSE-WIDTH"
    FIELD_RANGE = "M-RESPONSE-RANGE"
    UNSOLICITED_RESPONSE = "M-RESPONSE-UNSOLICITED"
    EXPECTATION_MISMATCH = "M-RESPONSE-EXPECTATION"
    OUTSTANDING = "M-RESPONSE-OUTSTANDING"


@dataclass(frozen=True)
class ModelViolation(AssertionError):
    """A concrete violation found by the independent model."""

    code: ModelViolationCode
    detail: str

    def __str__(self) -> str:
        return f"{self.code.value}: {self.detail}"


@dataclass(frozen=True)
class ModelSummary:
    """Immutable view of accepted and completed source obligations."""

    accepted_requests: int
    observed_responses: int
    outstanding_total: int
    outstanding_by_source: Mapping[int, int]


@dataclass(frozen=True)
class ResponseProperty:
    """Independent partial oracle for fields established by the spec."""

    fields: Mapping[str, int]
    exact: bool = False

    def __post_init__(self) -> None:
        payload = dict(self.fields)
        unknown = sorted(set(payload) - set(RESPONSE_FIELDS))
        if unknown:
            raise ValueError(f"unknown response property fields: {unknown!r}")
        if not payload:
            raise ValueError("a response property needs at least one field")
        for name, value in payload.items():
            width = RESPONSE_SPEC_WIDTHS[name]
            if type(value) is not int or not 0 <= value < (1 << width):
                raise ValueError(
                    f"invalid response property {name} for {width} bits: "
                    f"{value!r}"
                )
        object.__setattr__(self, "fields", MappingProxyType(payload))


def _require_unsigned_attribute(
    value: Any,
    *,
    name: str,
    width: int,
) -> int:
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(
            f"{name} must be an unsigned {width}-bit integer: {value!r}"
        )
    return value


class Slice1ReferenceModel:
    """Independent A-to-D identity and completion-property model.

    The model has no access to a DUT or to actual output values when creating
    an expectation.  ``expected_response_for`` derives its property solely
    from a previously accepted logical request.
    """

    def __init__(self) -> None:
        self._accepted: list[RequestLike] = []
        self._observed: list[ResponseLike] = []
        self._outstanding_by_source: Counter[int] = Counter()

    @staticmethod
    def validate_request(request: RequestLike) -> None:
        """Validate all accepted-request fields against the fixed port widths."""
        for name, width in REQUEST_SPEC_WIDTHS.items():
            if not hasattr(request, name):
                raise ValueError(f"accepted request is missing field {name!r}")
            _require_unsigned_attribute(
                getattr(request, name),
                name=f"A.{name}",
                width=width,
            )

    @staticmethod
    def expected_response_for(request: RequestLike) -> ResponseProperty:
        """Return the only response property justified by the derived spec.

        ``source`` is the sole exported request identity carried by D.  The
        remaining D fields are not constrained until an independent protocol
        contract confirms their mapping.
        """
        Slice1ReferenceModel.validate_request(request)
        return ResponseProperty(fields={"source": request.source}, exact=False)

    def accept_a(self, request: RequestLike) -> ResponseProperty:
        """Record one accepted A request and return its independent property."""
        expected = self.expected_response_for(request)
        self._accepted.append(request)
        self._outstanding_by_source[request.source] += 1
        return expected

    @staticmethod
    def _response_violations(
        response: ResponseLike,
        expected: ExpectationLike | None,
    ) -> list[ModelViolation]:
        required_response_attributes = set(RESPONSE_FIELDS) | {"sampled_widths"}
        missing_attributes = sorted(
            name
            for name in required_response_attributes
            if not hasattr(response, name)
        )
        if missing_attributes:
            raise TypeError(
                f"response is missing attributes: {missing_attributes!r}"
            )
        if expected is not None and not hasattr(expected, "fields"):
            raise TypeError("expected must expose an independent fields mapping")
        if expected is not None and not isinstance(expected.fields, Mapping):
            raise TypeError("expected.fields must be a mapping")

        violations: list[ModelViolation] = []
        sampled = dict(response.sampled_widths)
        missing = [name for name in RESPONSE_FIELDS if name not in sampled]
        extra = sorted(set(sampled) - set(RESPONSE_FIELDS))
        narrowed = {
            name: {
                "specification": RESPONSE_SPEC_WIDTHS[name],
                "sampled": sampled[name],
            }
            for name in RESPONSE_FIELDS
            if name in sampled
            and sampled[name] != RESPONSE_SPEC_WIDTHS[name]
        }
        if missing or extra or narrowed:
            violations.append(
                ModelViolation(
                    ModelViolationCode.WIDTH_MISMATCH,
                    "sampled D widths differ from specification: "
                    f"missing={missing!r}, extra={extra!r}, "
                    f"mismatched={narrowed!r}",
                )
            )

        invalid_values: dict[str, str] = {}
        for name in RESPONSE_FIELDS:
            value = getattr(response, name)
            width = RESPONSE_SPEC_WIDTHS[name]
            if type(value) is not int or not 0 <= value < (1 << width):
                invalid_values[name] = (
                    f"value={value!r}, expected {width}-bit unsigned integer"
                )
        if invalid_values:
            violations.append(
                ModelViolation(
                    ModelViolationCode.FIELD_RANGE,
                    f"invalid D response fields: {invalid_values!r}",
                )
            )

        if expected is not None:
            mismatches = {
                name: {
                    "expected": value,
                    "actual": getattr(response, name),
                }
                for name, value in expected.fields.items()
                if getattr(response, name) != value
            }
            if mismatches:
                violations.append(
                    ModelViolation(
                        ModelViolationCode.EXPECTATION_MISMATCH,
                        f"D response fields differ from supplied oracle: "
                        f"{mismatches!r}",
                    )
                )
        return violations

    def observe_d(
        self,
        response: ResponseLike,
        *,
        expected: ExpectationLike | None = None,
    ) -> None:
        """Validate one observed D handshake and consume one source obligation.

        Validation happens before state mutation.  A failed observation is not
        silently treated as a completed transaction.
        """
        violations = self._response_violations(response, expected)
        _require_unsigned_attribute(
            response.source,
            name="D.source",
            width=RESPONSE_SPEC_WIDTHS["source"],
        )
        if not self._outstanding_by_source[response.source]:
            violations.append(
                ModelViolation(
                    ModelViolationCode.UNSOLICITED_RESPONSE,
                    "D response has no accepted A request for "
                    f"source={response.source:#x}",
                )
            )
        if violations:
            raise violations[0]

        self._outstanding_by_source[response.source] -= 1
        if self._outstanding_by_source[response.source] == 0:
            del self._outstanding_by_source[response.source]
        self._observed.append(response)

    def pending_for_source(self, source: int) -> int:
        """Return the number of uncompleted accepted requests for ``source``."""
        _require_unsigned_attribute(
            source,
            name="source",
            width=REQUEST_SPEC_WIDTHS["source"],
        )
        return self._outstanding_by_source[source]

    def close(self) -> None:
        """Discard per-test history without consulting or mutating a DUT."""
        self._accepted.clear()
        self._observed.clear()
        self._outstanding_by_source.clear()

    def summary(self) -> ModelSummary:
        """Return an immutable conservation snapshot."""
        outstanding = dict(sorted(self._outstanding_by_source.items()))
        return ModelSummary(
            accepted_requests=len(self._accepted),
            observed_responses=len(self._observed),
            outstanding_total=sum(outstanding.values()),
            outstanding_by_source=MappingProxyType(outstanding),
        )

    def assert_quiescent(self) -> ModelSummary:
        """Require every accepted request to have exactly one response."""
        summary = self.summary()
        if summary.outstanding_total:
            outstanding_text = {
                f"0x{source:x}": count
                for source, count in summary.outstanding_by_source.items()
            }
            raise ModelViolation(
                ModelViolationCode.OUTSTANDING,
                "accepted requests remain without a matching D response: "
                f"{outstanding_text!r}",
            )
        return summary


def expected_response_properties(request: RequestLike) -> ResponseProperty:
    """Module-level oracle entry point for callers that do not need history."""
    return Slice1ReferenceModel.expected_response_for(request)
