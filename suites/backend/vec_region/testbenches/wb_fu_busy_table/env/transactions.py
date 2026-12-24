"""Strict legal-domain transaction types for the real WbFuBusyTable DUT.

The DUT has no ``ready`` and no output handshake.  A transaction is therefore
one accepted non-reset rising edge:

* **request**  - the stable ``valid``/``bits`` levels of both input channels
  driven before the edge (``EdgeRequest``);
* **acceptance** - the rising edge samples that request; ``valid=1`` is always
  accepted because there is nothing to reject it, while a high ``reset`` holds
  the windows at zero;
* **response / observation** - the registered ``busy3``/``busy4`` windows read
  after the edge (``EdgeResponse``), or any between-edge level read directly
  with ``env.observe()``;
* **settle** - ``env.finish()`` proves that every captured edge was checked and
  no reset-release obligation is still outstanding.

This module owns the *legal input domain* taken from the confirmed contract:
channels are exactly 3 and 4, ``valid`` is 0 or 1, ``bits`` is a 4-bit code
``0..15``.  Unknown or missing fields raise instead of being zero-filled, and
out-of-domain values raise instead of being truncated or coerced.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

CHANNELS = (3, 4)
WINDOW_WIDTH = 12
WINDOW_MASK = (1 << WINDOW_WIDTH) - 1
INDEX_WIDTH = 4
INDEX_MAX = (1 << INDEX_WIDTH) - 1
VALID_CODES = (0, 1)


class TransactionFieldError(ValueError):
    """A request/response field is missing, unknown or outside the legal domain."""


def _is_plain_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_channel(channel: Any) -> int:
    """Return a legal channel number or raise (bool/str/float are rejected)."""
    if not _is_plain_int(channel) or channel not in CHANNELS:
        raise TransactionFieldError(
            f"unsupported channel {channel!r}; legal channels are {CHANNELS}"
        )
    return channel


def check_valid(valid: Any) -> int:
    """Return the 0/1 valid code or raise; no truthiness coercion of other values."""
    if isinstance(valid, bool):
        return int(valid)
    if _is_plain_int(valid) and valid in VALID_CODES:
        return valid
    raise TransactionFieldError(
        f"illegal valid {valid!r}; legal valid codes are {VALID_CODES}"
    )


def check_bits(bits: Any) -> int:
    """Return the 4-bit index code 0..15 or raise; no masking/truncation."""
    if _is_plain_int(bits) and 0 <= bits <= INDEX_MAX:
        return bits
    raise TransactionFieldError(
        f"illegal bits {bits!r}; legal 4-bit index codes are 0..{INDEX_MAX}"
    )


def check_reset(level: Any) -> int:
    """Return the 0/1 reset level or raise."""
    if isinstance(level, bool):
        return int(level)
    if _is_plain_int(level) and level in VALID_CODES:
        return level
    raise TransactionFieldError(
        f"illegal reset level {level!r}; legal reset levels are {VALID_CODES}"
    )


def _field_set(value: Mapping[str, Any], *, name: str) -> "_Fields":
    expected = {"valid", "bits"}
    keys = set(value)
    if keys != expected:
        missing = sorted(expected - keys)
        unknown = sorted(keys - expected)
        raise TransactionFieldError(
            f"{name}: request fields must be exactly {sorted(expected)}; "
            f"missing={missing} unknown={unknown}"
        )
    return _Fields(valid=value["valid"], bits=value["bits"])


class _Fields:
    __slots__ = ("valid", "bits")

    def __init__(self, *, valid, bits):
        self.valid = valid
        self.bits = bits


@dataclass(frozen=True)
class ChannelRequest:
    """One channel's stable input level for a single accepted edge."""

    valid: int
    bits: int

    def __post_init__(self):
        object.__setattr__(self, "valid", check_valid(self.valid))
        object.__setattr__(self, "bits", check_bits(self.bits))

    @classmethod
    def idle(cls) -> "ChannelRequest":
        """Explicit idle channel: ``valid=0``, ``bits=0``; no default fill."""
        return cls(valid=0, bits=0)

    @classmethod
    def parse(cls, value: Any, *, name: str) -> "ChannelRequest":
        """Parse a channel input without silent defaults.

        Accepted forms are an existing ``ChannelRequest``, a two-item
        ``(valid, bits)`` tuple/list, or a mapping with exactly ``valid`` and
        ``bits``.  Anything else raises ``TransactionFieldError``.
        """
        if isinstance(value, cls):
            return value
        if isinstance(value, Mapping):
            fields = _field_set(value, name=name)
            return cls(valid=fields.valid, bits=fields.bits)
        if isinstance(value, (tuple, list)):
            if len(value) != 2:
                raise TransactionFieldError(
                    f"{name}: expected exactly 2 values (valid, bits), "
                    f"got {len(value)}"
                )
            return cls(valid=value[0], bits=value[1])
        raise TransactionFieldError(
            f"{name}: expected ChannelRequest, (valid, bits) or "
            f"{{'valid','bits'}}, got {type(value).__name__}"
        )

    def as_tuple(self) -> tuple:
        return (self.valid, self.bits)


@dataclass(frozen=True)
class EdgeRequest:
    """The two channel requests that are established before one rising edge."""

    ch3: ChannelRequest
    ch4: ChannelRequest

    def __post_init__(self):
        object.__setattr__(self, "ch3", ChannelRequest.parse(self.ch3, name="ch3"))
        object.__setattr__(self, "ch4", ChannelRequest.parse(self.ch4, name="ch4"))

    @classmethod
    def idle(cls) -> "EdgeRequest":
        """Explicit idle edge where both channels present ``valid=0``."""
        return cls(ch3=ChannelRequest.idle(), ch4=ChannelRequest.idle())

    @classmethod
    def from_mapping(cls, request: Mapping[str, Any]) -> "EdgeRequest":
        """Parse a full edge mapping; both channels are required, unknown keys fail."""
        if not isinstance(request, Mapping):
            raise TransactionFieldError(
                f"edge request must be a mapping with ch3 and ch4, "
                f"got {type(request).__name__}"
            )
        expected = {"ch3", "ch4"}
        keys = set(request)
        if keys != expected:
            missing = sorted(expected - keys)
            unknown = sorted(keys - expected)
            raise TransactionFieldError(
                f"edge request fields must be exactly {sorted(expected)}; "
                f"missing={missing} unknown={unknown}"
            )
        return cls(ch3=request["ch3"], ch4=request["ch4"])

    @classmethod
    def coerce(cls, request: Any) -> "EdgeRequest":
        if isinstance(request, cls):
            return request
        return cls.from_mapping(request)

    def channel(self, channel: Any) -> ChannelRequest:
        channel = check_channel(channel)
        return self.ch3 if channel == 3 else self.ch4


class EdgeResponse(dict):
    """Immutable-post-edge view of one accepted edge.

    The mapping keeps the flat monitor snapshot used by the independent checker
    and coverage sampler (``reset``, ``ch3_valid``, ..., ``busy3``, ``busy4``),
    while attributes expose the transaction-level distinction between accepted
    request and observed response.
    """

    def __init__(
        self,
        snapshot: Mapping[str, Any],
        *,
        request: EdgeRequest,
        edge: int,
        pre: Mapping[str, Any] | None = None,
    ):
        super().__init__(snapshot)
        self.request = request
        self.edge = edge
        self.pre = dict(pre) if pre is not None else None
        reset = bool(int(snapshot["reset"]))
        self.reset_held = reset
        self.sampled = True
        self.accepted = {
            channel: bool(int(snapshot[f"ch{channel}_valid"])) and not reset
            for channel in CHANNELS
        }

    @property
    def busy3(self) -> int:
        return int(self["busy3"])

    @property
    def busy4(self) -> int:
        return int(self["busy4"])

    def window(self, channel: Any) -> int:
        channel = check_channel(channel)
        return int(self[f"busy{channel}"])

    def accepted_valid(self, channel: Any) -> bool:
        channel = check_channel(channel)
        return self.accepted[channel]


__all__ = [
    "CHANNELS",
    "INDEX_MAX",
    "INDEX_WIDTH",
    "VALID_CODES",
    "WINDOW_MASK",
    "WINDOW_WIDTH",
    "ChannelRequest",
    "EdgeRequest",
    "EdgeResponse",
    "TransactionFieldError",
    "check_bits",
    "check_channel",
    "check_reset",
    "check_valid",
]
