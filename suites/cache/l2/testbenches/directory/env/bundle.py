"""Directory export binding and native bootstrap.

The Picker export encodes scalar XData widths as zero. The table below uses
logical widths from inputs/rtl2spec/evidence/ports.csv. Ordinary response
identity has no MSHR ID, and the tag export carries only the 30-bit tag.
"""

from types import MappingProxyType

from toffee import Bundle

from suites.cache.l2.dut.directory import xsp


META_PORTS = {
    "dirty": ("dirty", 1),
    "state": ("state", 2),
    "clients": ("clients", 1),
    "alias": ("alias", 2),
    "prefetch": ("prefetch", 1),
    "prefetch_src": ("prefetchSrc", 4),
    "accessed": ("accessed", 1),
    "tag_err": ("tagErr", 1),
    "data_err": ("dataErr", 1),
    "cdp_pf_depth": ("cdpPfDepth", 2),
}
REPLACER_PORTS = {
    "channel": ("channel", 3),
    "opcode": ("opcode", 3),
    "req_source": ("reqSource", 5),
    "refill_prefetch": ("refill_prefetch", 1),
}


def _fields(prefix, shape):
    return {field: (prefix + port, width) for field, (port, width) in shape.items()}


def _metadata(prefix, *, key_prefix="meta_"):
    return _fields(prefix, {f"{key_prefix}{key}": value for key, value in META_PORTS.items()})


MSHR0_PORTS = _fields("io_msInfo_0_bits_", {
    "channel": ("channel", 3),
    "set_index": ("set", 10),
    "way": ("way", 3),
    "tag": ("reqTag", 30),
    "req_source": ("reqSource", 5),
    "req_timer": ("reqTimer", 16),
    "will_free": ("willFree", 1),
    "alias_task": ("aliasTask", 1),
    "need_release": ("needRelease", 1),
    "block": ("blockRefill", 1),
    "meta_tag": ("metaTag", 30),
    "hit": ("dirHit", 1),
    "is_acq_or_prefetch": ("isAcqOrPrefetch", 1),
    "is_prefetch": ("isPrefetch", 1),
    "param": ("param", 3),
    "merge_a": ("mergeA", 1),
    "w_grantfirst": ("w_grantfirst", 1),
    "w_grantlast": ("w_grantlast", 1),
    "w_grant": ("w_grant", 1),
    "s_release": ("s_release", 1),
    "s_refill": ("s_refill", 1),
    "s_cmoresp": ("s_cmoresp", 1),
    "s_cmometaw": ("s_cmometaw", 1),
    "w_releaseack": ("w_releaseack", 1),
    "w_repl_resp": ("w_replResp", 1),
    "w_rprobeacklast": ("w_rprobeacklast", 1),
    "replace_data": ("replaceData", 1),
    "release_to_clean": ("releaseToClean", 1),
})

INPUTS = {
    "reset": ("reset", 1),
    "read_valid": ("io_read_valid", 1),
    "read_set": ("io_read_bits_set", 10),
    "read_tag": ("io_read_bits_tag", 30),
    "read_way_mask": ("io_read_bits_wayMask", 8),
    **_fields("io_read_bits_replacerInfo_", REPLACER_PORTS),
    "refill": ("io_read_bits_refill", 1),
    "mshr_id": ("io_read_bits_mshrId", 8),
    "ms0_valid": ("io_msInfo_0_valid", 1),
    **{f"ms0_{field}": spec for field, spec in MSHR0_PORTS.items()},
    **_metadata("io_msInfo_0_bits_meta_", key_prefix="ms0_meta_"),
    **{f"ms{slot}_valid": (f"io_msInfo_{slot}_valid", 1) for slot in range(1, 16)},
    "cmo_all": ("io_read_bits_cmoAll", 1),
    "cmo_way": ("io_read_bits_cmoWay", 3),
    "tag_valid": ("io_tagWReq_valid", 1),
    "tag_set": ("io_tagWReq_bits_set", 10),
    "tag_mask": ("io_tagWReq_bits_wayOH", 8),
    "tag_data": ("io_tagWReq_bits_wtag", 30),
    "meta_valid": ("io_metaWReq_valid", 1),
    "meta_set": ("io_metaWReq_bits_set", 10),
    "meta_mask": ("io_metaWReq_bits_wayOH", 8),
    **_metadata("io_metaWReq_bits_wmeta_"),
}
MSHR_EXTRA_INPUTS = {
    f"ms{slot}_{field.removeprefix('ms0_')}": (pin.replace("msInfo_0_", f"msInfo_{slot}_", 1), width)
    for slot in range(1, 16)
    for field, (pin, width) in INPUTS.items()
    if field.startswith("ms0_") and field != "ms0_valid"
}
OUTPUTS = {
    "read_ready": ("io_read_ready", 1),
    "resp_valid": ("io_resp_valid", 1),
    "hit": ("io_resp_bits_hit", 1),
    "set": ("io_resp_bits_set", 10),
    "tag": ("io_resp_bits_tag", 30),
    "way": ("io_resp_bits_way", 3),
    "way_oh": ("io_wayOH", 8),
    "error": ("io_resp_bits_error", 1),
    **_metadata("io_resp_bits_meta_", key_prefix="resp_meta_"),
    **_fields("io_resp_bits_replacerInfo_", {f"resp_{k}": v for k, v in REPLACER_PORTS.items()}),
    "replacement_valid": ("io_replResp_valid", 1),
    "replacement_set": ("io_replResp_bits_set", 10),
    "replacement_tag": ("io_replResp_bits_tag", 30),
    "replacement_way": ("io_replResp_bits_way", 3),
    "replacement_way_oh": ("io_replWayOH", 8),
    "replacement_id": ("io_replResp_bits_mshrId", 8),
    "replacement_retry": ("io_replResp_bits_retry", 1),
    "replacement_hold": ("io_replResp_bits_validHold", 1),
    "retry_fast_forward": ("io_retryFastFwd", 1),
    "cmo_hit_invalid": ("io_cmoHitInvalid", 1),
    "snoop_error": ("io_errOnSnp", 1),
    **_fields("io_replResp_bits_meta_", {f"repl_meta_{k}": v for k, v in META_PORTS.items()}),
    **_fields("io_metaOnHit_", {f"hit_meta_{k}": v for k, v in META_PORTS.items()}),
}


class DirectoryBundle(Bundle):
    """Bind named native pins and enforce one writer for each driven input."""

    def __init__(self, dut):
        if getattr(dut, "_directory_ports", None) is not None:
            raise RuntimeError("Directory already has a Bundle")
        for absent in ("io_resp_bits_mshrId", "io_resp_bits_wayOH"):
            if hasattr(dut, absent):
                raise ValueError(f"Directory observation contract changed: {absent}")
        if INPUTS.keys() & OUTPUTS.keys():
            raise ValueError("Duplicate Directory Bundle input/output key")
        declared = [name for name, _ in (*INPUTS.values(), *OUTPUTS.values())]
        if len(set(declared)) != len(declared):
            raise ValueError("Duplicate Directory physical port mapping")
        self._dut = dut
        self._clock_pin = self._checked_pin(dut, "clock", 1, xsp.XData.In)
        self._inputs = {
            field: self._checked_pin(dut, name, width, xsp.XData.In)
            for field, (name, width) in INPUTS.items()
        }
        self._outputs = {
            field: self._checked_pin(dut, name, width, xsp.XData.Out)
            for field, (name, width) in OUTPUTS.items()
        }
        used = set(declared) | {"clock"}
        self._idle_only = {
            name: pin for name, pin in vars(dut).items()
            if name not in used and isinstance(pin, xsp.XData) and pin.mIOType == xsp.XData.In
        }
        if len({id(pin) for pin in (
            self._clock_pin, *self._inputs.values(), *self._outputs.values(),
            *self._idle_only.values(),
        )}) != 1 + len(self._inputs) + len(self._outputs) + len(self._idle_only):
            raise ValueError("Aliased XData objects in Directory port binding")
        super().__init__({**self._inputs, **self._outputs}, path="directory")
        for pin in self._inputs.values():
            pin.AsImmWrite()
        self._claims = {}
        dut._directory_ports = self

    @staticmethod
    def _checked_pin(dut, name, width, direction):
        pin = getattr(dut, name, None)
        if not isinstance(pin, xsp.XData):
            raise ValueError(f"Missing native Directory port {name}")
        if pin.mIOType != direction:
            raise ValueError(f"Wrong direction for native Directory port {name}")
        actual_width = max(1, pin.mWidth)
        if actual_width != width:
            raise ValueError(f"Directory port {name}: expected {width} bits, got {actual_width}")
        return pin

    def claim_inputs(self, owner, fields):
        fields = tuple(fields)
        for field in fields:
            if field not in self._inputs:
                raise ValueError(f"Unknown Directory input {field}")
            if field in self._claims or fields.count(field) != 1:
                raise RuntimeError(f"Duplicate Directory input claim: {field}")
        self._claims.update(dict.fromkeys(fields, owner))

    def bind_multislot_inputs(self, owner):
        """Claim the remaining status payloads for the existing sole driver."""
        if not self._idle_initialized:
            raise RuntimeError("Initialize the inactive inputs before binding multi-slot status")
        for field, (name, width) in MSHR_EXTRA_INPUTS.items():
            pin = self._checked_pin(self._dut, name, width, xsp.XData.In)
            if pin is not self._idle_only.pop(name):
                raise RuntimeError(f"Directory input {name} was already bound")
            pin.AsImmWrite()
            self._inputs[field] = pin
        self.claim_inputs(owner, MSHR_EXTRA_INPUTS)

    def drive(self, owner, values):
        for field, value in values.items():
            if field not in self._claims or self._claims[field] is not owner:
                raise RuntimeError(f"Directory input {field} is not claimed by this writer")
            width = (INPUTS if field in INPUTS else MSHR_EXTRA_INPUTS)[field][1]
            if not isinstance(value, int) or not 0 <= value < 1 << width:
                raise ValueError(f"Invalid {width}-bit Directory input {field}: {value!r}")
        for field, value in values.items():
            self._inputs[field].Set(value)

    def sample(self, fields):
        return MappingProxyType({
            field: int((self._inputs[field] if field in self._inputs else self._outputs[field]).value)
            for field in fields
        })

    def _internal_pin(self, names, suffix, width):
        matches = [raw for path, raw in names.items()
                   if path == suffix or path.endswith("." + suffix)]
        if len(matches) != 1:
            raise ValueError(f"Missing unique Directory observation {suffix}: {matches}")
        pin = self._dut.GetInternalSignal(matches[0])
        if pin is None or max(1, pin.mWidth) != width:
            raise ValueError(f"Invalid Directory observation {suffix}")
        return pin

    def _internal_names(self):
        return {name.replace("__DOT__", "."): name for name in self._dut.GetInternalSignalList()}

    def _array_controls(self, array, parts, mask_width):
        names = self._internal_names()
        widths = {"RW0_en": 1, "RW0_wmode": 1, "RW0_addr": 9}
        if mask_width is not None:
            widths["RW0_wmask"] = mask_width
        return tuple(
            tuple(
                {field: self._internal_pin(
                    names, f"Directory.{array}.array_{bank}_{part}_0.array.array_ext.{field}", width,
                ) for field, width in widths.items()}
                for part in range(parts)
            )
            for bank in (0, 1)
        )

    def bind_meta_write_observation(self):
        """Return the actual write controls at each metadata macro memory."""
        return tuple(bank[0] for bank in self._array_controls("metaArray", 1, 8))

    def bind_refill_observation(self):
        """Bind read-only macro access controls and the PSEL state."""
        psel = self._internal_pin(self._internal_names(), "Directory.PSEL", 10)
        return psel, {
            "tag": self._array_controls("tagArray", 2, 4),
            "meta": self._array_controls("metaArray", 1, 8),
            "replacement": self._array_controls("replacer_sram_opt", 1, None),
            "origin": self._array_controls("origin_bit_opt", 1, 8),
        }

    def initialize_inactive_inputs(self):
        """Set static, unexercised producer and DFT pins idle before clock start."""
        if getattr(self, "_idle_initialized", False):
            raise RuntimeError("Directory static inputs already initialized")
        self._clock_pin.Set(0)
        for pin in self._idle_only.values():
            pin.Set(0)
        self._idle_initialized = True
