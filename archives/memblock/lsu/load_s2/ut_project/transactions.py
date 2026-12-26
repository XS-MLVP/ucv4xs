"""Transaction and response types for the LoadUnitS2 Toffee environment.

The request shape is exactly the 17 non-clock/reset input channels of the real
331-port DUT Bundle (203 input leaves).  `LoadUnitS2Request.from_channels()`
and every structural accessor reject missing or extra fields instead of
silently defaulting them to zero.  `idle()` is an explicit all-zero inactive
cycle template, not an implicit fallback.

No DUT implementation or output is read here.  The independent expected-value
calculation lives in `model.py` and consumes these immutable request values
only (plus the environment-controlled reset pin).
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from env.bundle import FIELD_BY_CHANNEL, INPUT_CHANNELS, OUTPUT_CHANNELS

TRANSACTION_INPUT_CHANNELS = tuple(
    channel for channel in INPUT_CHANNELS if channel != "clock_reset"
)
TRANSACTION_OUTPUT_CHANNELS = tuple(OUTPUT_CHANNELS)


def _normalize_channel(
    channel: str, values: Any, expected_fields: Mapping[str, Any]
) -> Mapping[str, int]:
    if not isinstance(values, Mapping):
        raise TypeError(f"channel {channel!r} values must be a mapping")
    expected = set(expected_fields)
    given = set(values)
    missing = sorted(expected - given)
    extra = sorted(given - expected)
    if missing or extra:
        raise ValueError(
            f"channel {channel!r} field mismatch: missing={missing}, extra={extra}"
        )
    normalized: dict[str, int] = {}
    for field in expected_fields:
        spec = expected_fields[field]
        value = values[field]
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise TypeError(
                f"{channel}.{field} must be an integer bit-vector value, got {value!r}"
            )
        if value < 0 or value >= (1 << spec.width):
            raise ValueError(
                f"{channel}.{field}={value} is outside its {spec.width}-bit unsigned range"
            )
        normalized[field] = int(value)
    return MappingProxyType(normalized)


def _normalize_input_channels(
    channels: Any,
) -> Mapping[str, Mapping[str, int]]:
    if not isinstance(channels, Mapping):
        raise TypeError("LoadUnitS2Request.channels must be a mapping")
    expected = set(TRANSACTION_INPUT_CHANNELS)
    given = set(channels)
    missing = sorted(expected - given)
    extra = sorted(given - expected)
    if missing or extra:
        raise ValueError(
            f"request channel mismatch: missing={missing}, extra={extra}"
        )
    normalized: dict[str, Mapping[str, int]] = {}
    for channel in TRANSACTION_INPUT_CHANNELS:
        normalized[channel] = _normalize_channel(
            channel, channels[channel], FIELD_BY_CHANNEL[channel]
        )
    return MappingProxyType(normalized)


def _normalize_output_channels(
    channels: Any,
) -> Mapping[str, Mapping[str, int]]:
    if not isinstance(channels, Mapping):
        raise TypeError("response channels must be a mapping")
    expected = set(TRANSACTION_OUTPUT_CHANNELS)
    given = set(channels)
    missing = sorted(expected - given)
    extra = sorted(given - expected)
    if missing or extra:
        raise ValueError(
            f"response channel mismatch: missing={missing}, extra={extra}"
        )
    normalized: dict[str, Mapping[str, int]] = {}
    for channel in TRANSACTION_OUTPUT_CHANNELS:
        normalized[channel] = _normalize_channel(
            channel, channels[channel], FIELD_BY_CHANNEL[channel]
        )
    return MappingProxyType(normalized)


@dataclass(frozen=True, slots=True)
class LoadUnitS2Request:
    """One complete cycle of LoadUnitS2 transaction-side inputs.

    Booleans are normalized to integer bit values.  Width bounds are checked
    against the declared export contract; semantic legal-domain encodings stay
    inferred/open as recorded in docs/spec/design/LoadUnitS2.md (S2-LEGAL-DOMAIN).
    """

    channels: Mapping[str, Mapping[str, int]]

    def __post_init__(self) -> None:
        object.__setattr__(self, "channels", _normalize_input_channels(self.channels))

    @classmethod
    def idle(cls) -> "LoadUnitS2Request":
        """Return the explicit inactive cycle template (all transaction inputs 0)."""
        return cls({
            channel: {field: 0 for field in FIELD_BY_CHANNEL[channel]}
            for channel in TRANSACTION_INPUT_CHANNELS
        })

    @classmethod
    def minimal_load(cls, **pipe_overrides: int) -> "LoadUnitS2Request":
        """Return the canonical minimal legal load candidate for API tests.

        The base values follow the inferred legal load premises of
        docs/spec/verification/LoadUnitS2.md S-PIPE-ADV-NORMAL / S-PIPE-PAYLOAD:
        pipe_in.valid=1, normal scalar load (instrType[2]=0), aligned, TLB hit
        (tlbAccessResult[1]=1, [2]=0), pbmt=0, size=2 with a matching 4-byte
        mask, distinct rob/lq/sq identities, and ready=1 for the RAR/RAW query
        inputs so the baseline load has no nack cause.  Producer encoding
        contracts are still open (S2-LEGAL-DOMAIN), so this is an inferred
        candidate baseline, not a confirmed encoding.  Callers override fields
        through validated pipe_in overrides or update_fields() and never rely
        on implicit zero fill.
        """
        base = cls.idle()
        base = base.update_fields(
            "pipe_in",
            valid=1,
            bits_accessType_instrType=0,
            bits_accessType_pftType=0,
            bits_accessType_pftCoh=0,
            bits_entrance=0,
            bits_uop_robIdx_flag=0,
            bits_uop_robIdx_value=0x11,
            bits_uop_robIdx_isFormer=0,
            bits_uop_lqIdx_flag=0,
            bits_uop_lqIdx_value=0x21,
            bits_uop_sqIdx_first_flag=0,
            bits_uop_sqIdx_second_flag=0,
            bits_uop_sqIdx_value=0x12,
            bits_uop_pdest=0x77,
            bits_uop_isRVC=1,
            bits_vaddr=0x5678,
            bits_fullva=0x5678,
            bits_size=2,
            bits_mask=0x000F,
            bits_paddr=0x1234,
            bits_align=1,
            bits_tlbAccessResult=0b010,
            bits_pbmt=0,
        )
        base = base.update_fields("rar_query_ready", ready=1)
        base = base.update_fields("raw_query_ready", ready=1)
        if pipe_overrides:
            base = base.update_fields("pipe_in", **pipe_overrides)
        return base

    @classmethod
    def from_channels(cls, channels: Mapping[str, Mapping[str, int]]) -> "LoadUnitS2Request":
        """Construct from a complete mapping; missing/extra channels or fields fail."""
        return cls(channels)

    def validate_domain(self) -> "LoadUnitS2Request":
        """Re-check the structural input domain and return this request.

        Every channel and field must be present exactly once with an integer
        value inside its declared unsigned width (booleans normalized).  The
        semantic producer encodings remain inferred/open (S2-LEGAL-DOMAIN) and
        are deliberately not invented here.
        """
        _normalize_input_channels(self.channels)
        return self

    @property
    def pipe_in(self) -> Mapping[str, int]:
        return self.channels["pipe_in"]

    def channel(self, name: str) -> Mapping[str, int]:
        try:
            return self.channels[name]
        except KeyError as error:
            raise KeyError(f"unknown transaction input channel: {name!r}") from error

    def replace_channel(
        self, channel: str, values: Mapping[str, int]
    ) -> "LoadUnitS2Request":
        if channel not in TRANSACTION_INPUT_CHANNELS:
            raise KeyError(f"unknown transaction input channel: {channel!r}")
        replacement = _normalize_channel(channel, values, FIELD_BY_CHANNEL[channel])
        updated = {name: dict(fields) for name, fields in self.channels.items()}
        updated[channel] = dict(replacement)
        return LoadUnitS2Request(updated)

    def update_fields(self, channel: str, **updates: int) -> "LoadUnitS2Request":
        """Copy this complete request and update named fields of one channel."""
        if channel not in TRANSACTION_INPUT_CHANNELS:
            raise KeyError(f"unknown transaction input channel: {channel!r}")
        fields = FIELD_BY_CHANNEL[channel]
        unknown = sorted(set(updates) - set(fields))
        if unknown:
            raise ValueError(f"unknown field(s) for {channel}: {unknown}")
        merged = dict(self.channels[channel])
        merged.update(updates)
        return self.replace_channel(channel, merged)

    def to_bundle_values(self) -> dict[str, dict[str, int]]:
        """Return a fresh nested mapping matching the input Bundle tree."""
        return {
            channel: dict(self.channels[channel])
            for channel in TRANSACTION_INPUT_CHANNELS
        }

    def pipe_identity(self) -> Mapping[str, int]:
        """Return the architectural identity fields carried by this request."""
        p = self.pipe_in
        return MappingProxyType({
            "rob_flag": p["bits_uop_robIdx_flag"],
            "rob_value": p["bits_uop_robIdx_value"],
            "rob_isFormer": p["bits_uop_robIdx_isFormer"],
            "lq_flag": p["bits_uop_lqIdx_flag"],
            "lq_value": p["bits_uop_lqIdx_value"],
            "sq_first_flag": p["bits_uop_sqIdx_first_flag"],
            "sq_second_flag": p["bits_uop_sqIdx_second_flag"],
            "sq_value": p["bits_uop_sqIdx_value"],
        })


@dataclass(frozen=True, slots=True)
class LoadUnitS2Response:
    """Immutable observed outputs and per-transaction outcome for one edge."""

    uid: int | None
    cycle_index: int
    channels: Mapping[str, Mapping[str, int]]
    expected_valid: int
    accepted: bool
    completed: bool
    cancelled: bool
    input_identity: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(self, "channels", _normalize_output_channels(self.channels))
        object.__setattr__(self, "input_identity", MappingProxyType(dict(self.input_identity)))

    @property
    def valid(self) -> int:
        return self.channels["pipe_out"]["valid"]

    @property
    def pipe_out(self) -> Mapping[str, int]:
        return self.channels["pipe_out"]

    def channel(self, name: str) -> Mapping[str, int]:
        try:
            return self.channels[name]
        except KeyError as error:
            raise KeyError(f"unknown transaction output channel: {name!r}") from error

    def field(self, channel: str, field: str) -> int:
        try:
            return self.channels[channel][field]
        except KeyError as error:
            raise KeyError(f"unknown output field: {channel}.{field}") from error

    def output_dict(self) -> dict[str, dict[str, int]]:
        return {channel: dict(values) for channel, values in self.channels.items()}
