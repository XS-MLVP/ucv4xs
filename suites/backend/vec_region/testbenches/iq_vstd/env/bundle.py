"""Toffee Bundle for the real IssueQueueVstd native DUT.

The bundle is the single place that maps the logical channels to the exported
picker pins. It is built with :meth:`toffee.Bundle.bind` from :class:`Field`
specs, so every leaf is width-checked by Toffee, and this module additionally
checks direction, complete export coverage and single ownership. A missing
field, an unexpected exported pin, a direction or width mismatch, or a
duplicate claim raises :class:`BundleError`; no field is silently created or
zero-filled.

The field list is derived from the frozen RTL port surface
(``IssueQueueVstd_RTL/IssueQueueVstd.sv`` and the built
``dut/IssueQueueVstd/IssueQueueVstd_top.sv``) and from the accepted design
spec ``docs/spec/design/IssueQueueVstd.md``. It re-uses the existing
``DUTIssueQueueVstd`` pin bindings instead of recreating the picker layer.
"""

from __future__ import annotations

from toffee import Bundle, Field
from toffee.signals import write_signal


class BundleError(RuntimeError):
    """Raised when the exported port surface does not match the DUT contract."""


_ENQ_BITS = (
    ("fuType", 32),
    ("opcode", 12),
    ("src12Rev", 1),
    ("srcType_0", 4),
    ("uopIdx", 3),
    ("latency", 3),
    ("robIdx_flag", 1),
    ("robIdx_value", 8),
    ("robIdx_isFormer", 1),
    ("chanelIdx", 3),
    ("psrc_0", 8),
    ("pdest", 8),
    ("srcState_0", 1),
    ("sqIdx_first_flag", 1),
    ("sqIdx_second_flag", 1),
    ("sqIdx_value", 6),
)

_ISSUE_BITS = (
    ("valid", 1),
    ("fuType", 32),
    ("opcode", 12),
    ("robIdx_flag", 1),
    ("robIdx_value", 8),
    ("robIdx_isFormer", 1),
    ("chanelIdx", 3),
    ("uopIdx", 3),
    ("gpRen_0", 1),
    ("fpRen_0", 1),
    ("vpRen_0", 1),
    ("psrc_0", 8),
    ("bypassDelay_0", 2),
    ("bypassSource_0_idx", 4),
    ("pdest", 8),
    ("latency", 3),
    ("sqIdx_first_flag", 1),
    ("sqIdx_second_flag", 1),
    ("sqIdx_value", 6),
    ("src12Rev", 1),
)


def _field_specs():
    specs = [
        ("clock", "clock", "clock", "in", 1),
        ("clock", "reset", "reset", "in", 1),
        ("flush", "valid", "in_flush_valid", "in", 1),
        ("flush", "level", "in_flush_bits_level", "in", 1),
        ("flush", "robIdx_flag", "in_flush_bits_robIdx_flag", "in", 1),
        ("flush", "robIdx_value", "in_flush_bits_robIdx_value", "in", 8),
        ("flush", "robIdx_isFormer", "in_flush_bits_robIdx_isFormer", "in", 1),
        ("resp", "is0_fail", "in_resps_is0_0_fail", "in", 1),
        ("resp", "is0_success", "in_resps_is0_0_success", "in", 1),
        ("resp", "is1_fail", "in_resps_is1_0_fail", "in", 1),
        ("resp", "is1_success", "in_resps_is1_0_success", "in", 1),
        ("capacity", "canAccept", "out_canAccept", "out", 1),
    ]

    for port in (0, 1):
        specs.append(("enq%d" % port, "valid", "in_enq_%d_valid" % port, "in", 1))
        for key, width in _ENQ_BITS:
            specs.append(
                ("enq%d" % port, key, "in_enq_%d_bits_%s" % (port, key), "in", width)
            )

    for key, width in _ISSUE_BITS:
        pin = "out_deq_0_%s" % ("bits_" + key if key != "valid" else key)
        specs.append(("issue", key, pin, "out", width))

    for index in range(9):
        prefix = "in_wakeup_gpWbVec_%d_" % index
        channel = "wakeup_gp_%d" % index
        specs.append((channel, "wen", prefix + "wen", "in", 1))
        specs.append((channel, "pdest", prefix + "pdest", "in", 8))
    for index in range(7):
        prefix = "in_wakeup_fpWbVec_%d_" % index
        channel = "wakeup_fp_%d" % index
        specs.append((channel, "wen", prefix + "wen", "in", 1))
        specs.append((channel, "pdest", prefix + "pdest", "in", 8))
        specs.append((channel, "delay", prefix + "delay", "in", 2))
    for index in range(7):
        prefix = "in_wakeup_vpWbM3Vec_%d_" % index
        channel = "wakeup_vp_%d" % index
        specs.append((channel, "wen", prefix + "wen", "in", 1))
        specs.append((channel, "pdest", prefix + "pdest", "in", 7))
        specs.append((channel, "delay", prefix + "delay", "in", 2))

    return specs


def _is_pin(obj):
    return all(
        hasattr(obj, attr)
        for attr in ("mWidth", "mIOType", "value", "BindNativeData")
    )


def _exported_pins(dut):
    pins = {}
    try:
        keys = list(dut.GetXPort().GetKeys())
    except Exception:
        keys = []
    for key in keys:
        signal = getattr(dut, key, None)
        if _is_pin(signal):
            pins[key] = signal
    if not pins:
        for name in dir(dut):
            if name.startswith("_"):
                continue
            signal = getattr(dut, name, None)
            if _is_pin(signal):
                pins[name] = signal
    return pins


def _build_schema(dut):
    specs = _field_specs()
    expected = {pin for _, _, pin, _, _ in specs}
    actual = _exported_pins(dut)

    missing = sorted(expected - set(actual))
    unexpected = sorted(set(actual) - expected)
    if missing:
        raise BundleError("missing exported DUT fields: %s" % ", ".join(missing))
    if unexpected:
        raise BundleError(
            "unclaimed/extra exported DUT fields: %s" % ", ".join(unexpected)
        )

    schema = {}
    ownership = {}
    for channel, key, pin, direction, width in specs:
        if pin in ownership:
            raise BundleError(
                "claim conflict: %s already owned by %s" % (pin, ownership[pin])
            )
        signal = actual[pin]
        if direction == "in" and not signal.IsInIO():
            raise BundleError("direction mismatch: %s expected input" % pin)
        if direction == "out" and not signal.IsOutIO():
            raise BundleError("direction mismatch: %s expected output" % pin)
        ownership[pin] = "%s.%s" % (channel, key)
        schema.setdefault(channel, {})[key] = Field(signal, width)
    return schema, ownership


def _as_int(value):
    as_int = getattr(value, "as_int", None)
    if callable(as_int):
        return int(as_int())
    return int(value)


class IssueQueueVstdBundle(Bundle):
    """Validated Toffee Bundle over the frozen IssueQueueVstd export (126 pins)."""

    __slots__ = ("dut", "_ownership", "_pin_of", "_directions")

    def __init__(self, dut):
        schema, ownership = _build_schema(dut)
        bound = Bundle.bind(dut, schema, path="IssueQueueVstd")
        Bundle.__init__(self, bound.fields, path="IssueQueueVstd")
        self.dut = dut
        self._ownership = ownership
        self._pin_of = {
            (channel, key): pin for channel, key, pin, _, _ in _field_specs()
        }
        self._directions = {
            pin: direction for _, _, pin, direction, _ in _field_specs()
        }

    def channel(self, name):
        try:
            return self._fields[name]
        except KeyError:
            raise BundleError("unknown channel: %s" % name)

    def field(self, channel, key):
        try:
            return self.channel(channel)[key]
        except KeyError:
            raise BundleError("unknown field %s.%s" % (channel, key))

    def signals(self, channel):
        node = self.channel(channel)
        return {key: node[key] for key in node}

    def snapshot(self, channel):
        sampled = self.channel(channel).sample()
        return {name: _as_int(sampled[name]) for name in sampled}

    def write(self, channel, **values):
        node = self.channel(channel)
        unknown = sorted(set(values) - set(node))
        if unknown:
            raise BundleError(
                "unknown field(s) for channel %s: %s" % (channel, ", ".join(unknown))
            )
        for key, value in values.items():
            write_signal(node[key], value, "%s.%s" % (channel, key))

    def direction_of(self, channel, key):
        pin = self._pin_of.get((channel, key))
        if pin is None:
            raise BundleError("unknown field %s.%s" % (channel, key))
        return self._directions[pin]

    def input_channels(self):
        channels = {}
        for (channel, key), pin in self._pin_of.items():
            if self._directions[pin] == "in":
                channels.setdefault(channel, []).append(key)
        return channels

    def claimed_pins(self):
        return set(self._ownership)

    def ownership(self):
        return dict(self._ownership)


def build_bundle(dut):
    return IssueQueueVstdBundle(dut)


__all__ = [
    "BundleError",
    "IssueQueueVstdBundle",
    "build_bundle",
]
