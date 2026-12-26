"""Transaction types and field validation for the combinational DCacheEccDetect_160.

Only the two real input ports (io_valid, io_encoded) and three real output
ports (io_errorMask, io_correctable, io_uncorrectable) are represented. No
clock, reset, handshake or transaction ID exists in hardware; error_vector is
optional stimulus provenance used only for coverage bucketing and is never
consulted by the independent expected model. Missing required fields, unknown
fields and out-of-range values raise instead of defaulting silently.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

DATA_BITS = 36
ENCODED_BITS = 43
OVERALL_BIT = 42
ENCODED_LIMIT = 1 << ENCODED_BITS
MASK_LIMIT = 1 << DATA_BITS

REQUEST_REQUIRED_FIELDS = ("valid", "encoded")
REQUEST_OPTIONAL_FIELDS = ("error_vector",)
REQUEST_FIELDS = REQUEST_REQUIRED_FIELDS + REQUEST_OPTIONAL_FIELDS
RESPONSE_FIELDS = ("error_mask", "correctable", "uncorrectable")


@dataclass(frozen=True, slots=True)
class EccRequest:
    """One combinational evaluation request on the real DUT input ports.

    Legal domain: valid in {0, 1}; encoded in [0, 2^43); optional error_vector
    in [0, 2^43). Booleans are rejected as integers. Constructing with missing
    required fields or unexpected keywords fails immediately; from_fields()
    gives the same exact-field rejection for mapping inputs.
    """

    valid: int
    encoded: int
    error_vector: int | None = None

    def __post_init__(self) -> None:
        if isinstance(self.valid, bool) or not isinstance(self.valid, int):
            raise ValueError(f"io_valid must be integer 0/1, got {self.valid!r}")
        if self.valid not in (0, 1):
            raise ValueError(f"io_valid must be 0 or 1, got {self.valid!r}")
        if isinstance(self.encoded, bool) or not isinstance(self.encoded, int):
            raise ValueError(f"io_encoded must be an integer, got {self.encoded!r}")
        if not 0 <= self.encoded < ENCODED_LIMIT:
            raise ValueError(
                f"io_encoded out of 43-bit range: {self.encoded:#x}"
            )
        if self.error_vector is not None:
            if isinstance(self.error_vector, bool) or not isinstance(
                self.error_vector, int
            ):
                raise ValueError(
                    f"error_vector must be an integer, got {self.error_vector!r}"
                )
            if not 0 <= self.error_vector < ENCODED_LIMIT:
                raise ValueError(
                    f"error_vector out of 43-bit range: {self.error_vector:#x}"
                )

    @classmethod
    def from_fields(cls, fields: Mapping[str, Any]) -> "EccRequest":
        """Build a request from an exact field mapping.

        Missing required fields and unexpected keys are rejected explicitly
        instead of being zero-filled or ignored.
        """
        if not isinstance(fields, Mapping):
            raise TypeError(
                f"EccRequest.from_fields requires a mapping, got {type(fields).__name__}"
            )
        provided = set(fields)
        unknown = sorted(provided - set(REQUEST_FIELDS))
        missing = [name for name in REQUEST_REQUIRED_FIELDS if name not in provided]
        if missing or unknown:
            raise ValueError(
                "EccRequest.from_fields requires exact fields "
                f"{REQUEST_REQUIRED_FIELDS} with optional {REQUEST_OPTIONAL_FIELDS}; "
                f"missing={missing}, unexpected={unknown}"
            )
        return cls(
            valid=fields["valid"],
            encoded=fields["encoded"],
            error_vector=fields.get("error_vector"),
        )


@dataclass(frozen=True, slots=True)
class EccResponse:
    """One combinational response captured from the three real output ports."""

    error_mask: int
    correctable: int
    uncorrectable: int

    def __post_init__(self) -> None:
        if isinstance(self.error_mask, bool) or not isinstance(self.error_mask, int):
            raise ValueError(
                f"io_errorMask must be an integer, got {self.error_mask!r}"
            )
        if not 0 <= self.error_mask < MASK_LIMIT:
            raise ValueError(
                f"io_errorMask out of 36-bit range: {self.error_mask:#x}"
            )
        for field_name in ("correctable", "uncorrectable"):
            value = getattr(self, field_name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(
                    f"io_{field_name} must be integer 0/1, got {value!r}"
                )
            if value not in (0, 1):
                raise ValueError(
                    f"io_{field_name} must be 0 or 1, got {value!r}"
                )

    def as_dict(self) -> dict[str, int]:
        return {
            "error_mask": self.error_mask,
            "correctable": self.correctable,
            "uncorrectable": self.uncorrectable,
        }
