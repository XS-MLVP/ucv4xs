"""Transaction definitions for PTWRepeaterNB.

Field widths and legal domains come from PTWRepeaterNB/component_spec.md
(p-req, p-resp, appendix A). Constructors reject missing or out-of-range fields
instead of filling defaults.

The public transaction API distinguishes four events:
- offering a transaction to the DUT input (``offer_request``/``offer_response``),
- acceptance at the input handshake (``OfferOutcome.accepted``),
- delivery at the output handshake (``request_sample``/``response_sample``),
- settling all obligations (``PTWRepeaterEnv.finish``).

Sampled records keep the widths actually read on this observation separate from
the full specification widths used to validate independent expectations, so a
truncated port is reported as a width gap instead of silently shrinking the
requirement.
"""

from __future__ import annotations

from dataclasses import dataclass

from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent.bundle import (
    RESPONSE_FIELDS,
    RESPONSE_WIDTHS,
    response_values,
)

VPN_BITS = 38
S2XLATE_BITS = 2

REQUEST_SAMPLE_WIDTHS = {"valid": 1, "vpn": VPN_BITS, "s2xlate": S2XLATE_BITS}
RESPONSE_SAMPLE_WIDTHS = {"valid": 1, **RESPONSE_WIDTHS}


def _validate_sample(kind: str, valid: int, widths, spec: dict[str, int]) -> None:
    if type(valid) is not int or valid not in (0, 1):
        raise ValueError(f"invalid {kind} valid={valid!r}")
    names = [name for name, _ in widths]
    if len(names) != len(set(names)):
        raise ValueError(f"{kind} width record contains duplicate fields")
    missing = sorted(set(spec) - set(names))
    extra = sorted(set(names) - set(spec))
    if missing or extra:
        raise ValueError(
            f"{kind} width record must be complete; missing={missing} extra={extra}"
        )
    for name, width in widths:
        if type(width) is not int or width < 1:
            raise ValueError(
                f"invalid sampled width for {kind}.{name}: {width!r}"
            )


def _width_mismatches(widths, spec: dict[str, int]) -> dict[str, tuple[int, int]]:
    actual = dict(widths)
    return {
        name: (spec_width, actual[name])
        for name, spec_width in spec.items()
        if actual[name] != spec_width
    }


@dataclass(frozen=True)
class Request:
    vpn: int
    s2xlate: int

    def __post_init__(self):
        if type(self.vpn) is not int or not 0 <= self.vpn < (1 << VPN_BITS):
            raise ValueError(f"vpn must be an int in [0, 2**{VPN_BITS}), got {self.vpn!r}")
        if type(self.s2xlate) is not int or not 0 <= self.s2xlate < (1 << S2XLATE_BITS):
            raise ValueError(f"s2xlate must be an int in [0, 4), got {self.s2xlate!r}")

    def as_payload(self) -> dict[str, int]:
        return {"valid": 1, "vpn": self.vpn, "s2xlate": self.s2xlate}

    def payload_fields(self) -> dict[str, int]:
        return {"vpn": self.vpn, "s2xlate": self.s2xlate}

    def expected_delivery(self) -> dict[str, int]:
        """Fixed-answer independent expectation at specification width."""
        return {"valid": 1, "vpn": self.vpn, "s2xlate": self.s2xlate}


@dataclass(frozen=True)
class Response:
    fields: tuple[tuple[str, int], ...]

    def __post_init__(self):
        expected_names = tuple(name for name, _ in RESPONSE_FIELDS)
        actual_names = tuple(name for name, _ in self.fields)
        if actual_names != expected_names:
            raise ValueError("Response requires all response fields in canonical order")
        for name, width in RESPONSE_FIELDS:
            value = dict(self.fields)[name]
            if type(value) is not int or not 0 <= value < (1 << width):
                raise ValueError(f"invalid response {name}={value!r} for width {width}")

    @classmethod
    def from_mapping(cls, fields: dict[str, int]) -> "Response":
        if set(fields) != set(RESPONSE_WIDTHS):
            missing = sorted(set(RESPONSE_WIDTHS) - set(fields))
            extra = sorted(set(fields) - set(RESPONSE_WIDTHS))
            raise ValueError(f"response fields must be complete; missing={missing} extra={extra}")
        return cls(tuple((name, fields[name]) for name, _ in RESPONSE_FIELDS))

    @classmethod
    def from_overrides(cls, **overrides: int) -> "Response":
        """Build a complete response from explicit overrides over an all-zero base.

        Use ``from_mapping`` when every field must be supplied by the caller.
        """
        values = response_values(overrides)
        return cls(tuple((name, values[name]) for name, _ in RESPONSE_FIELDS))

    def as_mapping(self) -> dict[str, int]:
        return dict(self.fields)

    def as_payload(self) -> dict[str, int]:
        return {"valid": 1, **self.as_mapping()}

    def expected_delivery(self) -> dict[str, int]:
        """Fixed-answer independent expectation at specification width."""
        return {"valid": 1, **self.as_mapping()}

    def fault_flags(self) -> tuple[int, int, int, int]:
        mapping = self.as_mapping()
        return (
            mapping["s1_pf"],
            mapping["s1_af"],
            mapping["s2_gpf"],
            mapping["s2_gaf"],
        )


@dataclass(frozen=True)
class RequestSample:
    """QO payload together with the widths actually sampled on this read."""

    request: Request
    valid: int
    widths: tuple[tuple[str, int], ...]

    def __post_init__(self):
        _validate_sample("request", self.valid, self.widths, REQUEST_SAMPLE_WIDTHS)

    def as_record(self) -> dict[str, int]:
        return {"valid": self.valid, **self.request.payload_fields()}

    def width_mismatches(self) -> dict[str, tuple[int, int]]:
        return _width_mismatches(self.widths, REQUEST_SAMPLE_WIDTHS)


@dataclass(frozen=True)
class ResponseSample:
    """RO payload together with the widths actually sampled on this read.

    ``response`` is validated at full specification width (all 268 bits) so the
    independent expectation is never truncated to the observed port. Any actual
    width difference is kept in ``width_mismatches()``.
    """

    response: Response
    valid: int
    widths: tuple[tuple[str, int], ...]

    def __post_init__(self):
        _validate_sample("response", self.valid, self.widths, RESPONSE_SAMPLE_WIDTHS)

    def as_record(self) -> dict[str, int]:
        return {"valid": self.valid, **self.response.as_mapping()}

    def width_mismatches(self) -> dict[str, tuple[int, int]]:
        return _width_mismatches(self.widths, RESPONSE_SAMPLE_WIDTHS)


def minimal_request() -> Request:
    """Smallest legal request transaction (all-zero 38+2 bit payload)."""
    return Request(vpn=0, s2xlate=0)


def minimal_response() -> Response:
    """Smallest legal response transaction (all-zero 268-bit payload)."""
    return Response.from_overrides()
