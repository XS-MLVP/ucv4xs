"""TLB_2 transaction environment, port bundles and public transaction API.

``TLB2Ports`` binds every TLB_2 input and output channel to the generated DUT
pins with ``Bundle.bind``.  Each leaf declares its specification width via
``Field`` so binding fails immediately on a missing/renamed port or a width
change.  Inputs are driven as one complete shape per clock cycle; outputs are
captured as one immutable same-edge snapshot per cycle so both lanes and the
Protect/Walk/Events sidebands are sampled together.

``TLB2Env`` owns the single ``XCommClockBackend`` and ``Execution`` that
advance the clock.  Tests only call its transaction methods and never write
DUT pins or call ``Step`` directly.  The public API keeps four distinct
phases:

* ``send_request`` validates and queues a complete input cycle (发出请求);
* ``accept`` advances one non-reset rising edge where active query lanes are
  sampled (被接受, no ready/backpressure);
* ``response_for`` returns the immutable same-edge Reply/Protect/Walk/Events
  snapshot with its actual sampled leaf widths (返回响应);
* ``finish`` reconciles accepted/responded counts and width evidence without
  stepping, resetting or fabricating responses (结束检查).

Input construction rejects unknown fields, missing required query fields and
values outside the declared unsigned port width.  Responses retain the actual
sampled widths while expected values keep the specification widths, so a
binding truncation is reported instead of hidden.  The clock latency contract
is the one in the confirmed TLB_2 specification: inputs present before rising
edge N appear in Reply/Protect/Walk after edge N (one-cycle pipeline).  Events
lag the response condition by two additional edges, so callers track that
history themselves rather than letting ``finish`` fabricate values.
"""

import operator
from collections.abc import Mapping

from toffee import (
    Bundle,
    CombStable,
    Execution,
    FallingEdge,
    Field,
    RisingEdge,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.dtlb_store.coverage import TLB2CoverageModel, bind_perf_group
from suites.memblock.mmu.testbenches.dtlb_store.env.ucagent.coverage_observer import TLB2CoverageObserver


def _query_schema(lane):
    """Schema for one requestor query lane."""
    prefix = f"io_requestor_{lane}_"
    return {
        "valid": Field(prefix + "req_valid", width=1),
        "vaddr": Field(prefix + "req_bits_vaddr", width=50),
        "fullva": Field(prefix + "req_bits_fullva", width=64),
        "checkfullva": Field(prefix + "req_bits_checkfullva", width=1),
        "cmd": Field(prefix + "req_bits_cmd", width=3),
        "hyperinst": Field(prefix + "req_bits_hyperinst", width=1),
        "from_hw_prefetch": Field(prefix + "req_bits_fromHwPrefetch", width=1),
        "rob_idx_flag": Field(prefix + "req_bits_debug_robIdx_flag", width=1),
        "rob_idx_value": Field(prefix + "req_bits_debug_robIdx_value", width=8),
        "rob_idx_is_former": Field(prefix + "req_bits_debug_robIdx_isFormer", width=1),
        "kill": Field(prefix + "req_kill", width=1),
    }


def _reply_schema(lane):
    """Schema for one requestor reply lane."""
    prefix = f"io_requestor_{lane}_resp_"
    return {
        "valid": Field(prefix + "valid", width=1),
        "paddr_0": Field(prefix + "bits_paddr_0", width=48),
        "gpaddr_0": Field(prefix + "bits_gpaddr_0", width=64),
        "fullva": Field(prefix + "bits_fullva", width=64),
        "pbmt_0": Field(prefix + "bits_pbmt_0", width=2),
        "miss": Field(prefix + "bits_miss", width=1),
        "is_for_vs_nonleaf_pte": Field(prefix + "bits_isForVSnonLeafPTE", width=1),
        "va_need_ext": Field(prefix + "bits_excp_0_vaNeedExt", width=1),
        "is_hyper": Field(prefix + "bits_excp_0_isHyper", width=1),
        "gpf_ld": Field(prefix + "bits_excp_0_gpf_ld", width=1),
        "gpf_st": Field(prefix + "bits_excp_0_gpf_st", width=1),
        "pf_ld": Field(prefix + "bits_excp_0_pf_ld", width=1),
        "pf_st": Field(prefix + "bits_excp_0_pf_st", width=1),
        "af_ld": Field(prefix + "bits_excp_0_af_ld", width=1),
        "af_st": Field(prefix + "bits_excp_0_af_st", width=1),
    }


def _walk_schema(lane):
    """Schema for one PTW walk request lane."""
    prefix = f"io_ptw_req_{lane}_"
    return {
        "valid": Field(prefix + "valid", width=1),
        "vpn": Field(prefix + "bits_vpn", width=38),
        "s2xlate": Field(prefix + "bits_s2xlate", width=2),
        "get_gpa": Field(prefix + "bits_getGpa", width=1),
        "from_hw_prefetch": Field(prefix + "bits_fromHwPrefetch", width=1),
    }


def _protect_schema(lane):
    """Schema for one Protect sideband channel (PMP + mode)."""
    prefix = f"io_pmp_{lane}_"
    return {
        "valid": Field(prefix + "valid", width=1),
        "addr": Field(prefix + "bits_addr", width=48),
        "cmd": Field(prefix + "bits_cmd", width=3),
        "pmp_mode": Field(f"io_pmpMode_{lane}", width=2),
    }


def _input_schema():
    """Schema for every driven (input) channel, grouped by producer role."""
    return {
        "config": {
            "satp_mode": Field("io_csr_satp_mode", width=4),
            "satp_asid": Field("io_csr_satp_asid", width=16),
            "satp_changed": Field("io_csr_satp_changed", width=1),
            "vsatp_mode": Field("io_csr_vsatp_mode", width=4),
            "vsatp_asid": Field("io_csr_vsatp_asid", width=16),
            "vsatp_changed": Field("io_csr_vsatp_changed", width=1),
            "hgatp_mode": Field("io_csr_hgatp_mode", width=4),
            "hgatp_vmid": Field("io_csr_hgatp_vmid", width=16),
            "hgatp_changed": Field("io_csr_hgatp_changed", width=1),
            "mbmc_bme": Field("io_csr_mbmc_BME", width=1),
            "mbmc_cmode": Field("io_csr_mbmc_CMODE", width=1),
            "priv_mxr": Field("io_csr_priv_mxr", width=1),
            "priv_sum": Field("io_csr_priv_sum", width=1),
            "priv_vmxr": Field("io_csr_priv_vmxr", width=1),
            "priv_vsum": Field("io_csr_priv_vsum", width=1),
            "priv_virt": Field("io_csr_priv_virt", width=1),
            "priv_virt_changed": Field("io_csr_priv_virtChanged", width=1),
            "priv_fence_virt": Field("io_csr_priv_fenceVirt", width=1),
            "priv_spvp": Field("io_csr_priv_spvp", width=1),
            "priv_imode": Field("io_csr_priv_imode", width=2),
            "priv_dmode": Field("io_csr_priv_dmode", width=2),
            "pf_refresh_enable": Field("io_csr_pfRefresh_enable", width=1),
            "pmm_mseccfg": Field("io_csr_pmm_mseccfg", width=2),
            "pmm_menvcfg": Field("io_csr_pmm_menvcfg", width=2),
            "pmm_henvcfg": Field("io_csr_pmm_henvcfg", width=2),
            "pmm_hstatus": Field("io_csr_pmm_hstatus", width=2),
            "pmm_senvcfg": Field("io_csr_pmm_senvcfg", width=2),
        },
        "fence": {
            "valid": Field("io_sfence_valid", width=1),
            "rs1": Field("io_sfence_bits_rs1", width=1),
            "rs2": Field("io_sfence_bits_rs2", width=1),
            "addr": Field("io_sfence_bits_addr", width=50),
            "id": Field("io_sfence_bits_id", width=16),
            "hv": Field("io_sfence_bits_hv", width=1),
            "hg": Field("io_sfence_bits_hg", width=1),
        },
        "redirect": {
            "valid": Field("io_redirect_valid", width=1),
            "level": Field("io_redirect_bits_level", width=1),
            "rob_idx_flag": Field("io_redirect_bits_robIdx_flag", width=1),
            "rob_idx_value": Field("io_redirect_bits_robIdx_value", width=8),
            "rob_idx_is_former": Field("io_redirect_bits_robIdx_isFormer", width=1),
        },
        "rob_pending": {
            "flag": Field("io_robPendingPtr_flag", width=1),
            "value": Field("io_robPendingPtr_value", width=8),
            "is_former": Field("io_robPendingPtr_isFormer", width=1),
        },
        "ptw_resp": {
            "valid": Field("io_ptw_resp_valid", width=1),
            "s2xlate": Field("io_ptw_resp_bits_s2xlate", width=2),
            "s1_entry_tag": Field("io_ptw_resp_bits_s1_entry_tag", width=35),
            "s1_entry_asid": Field("io_ptw_resp_bits_s1_entry_asid", width=16),
            "s1_entry_vmid": Field("io_ptw_resp_bits_s1_entry_vmid", width=14),
            "s1_entry_n": Field("io_ptw_resp_bits_s1_entry_n", width=1),
            "s1_entry_pbmt": Field("io_ptw_resp_bits_s1_entry_pbmt", width=2),
            "s1_entry_perm_d": Field("io_ptw_resp_bits_s1_entry_perm_d", width=1),
            "s1_entry_perm_a": Field("io_ptw_resp_bits_s1_entry_perm_a", width=1),
            "s1_entry_perm_g": Field("io_ptw_resp_bits_s1_entry_perm_g", width=1),
            "s1_entry_perm_u": Field("io_ptw_resp_bits_s1_entry_perm_u", width=1),
            "s1_entry_perm_x": Field("io_ptw_resp_bits_s1_entry_perm_x", width=1),
            "s1_entry_perm_w": Field("io_ptw_resp_bits_s1_entry_perm_w", width=1),
            "s1_entry_perm_r": Field("io_ptw_resp_bits_s1_entry_perm_r", width=1),
            "s1_entry_level": Field("io_ptw_resp_bits_s1_entry_level", width=2),
            "s1_entry_v": Field("io_ptw_resp_bits_s1_entry_v", width=1),
            "s1_entry_ppn": Field("io_ptw_resp_bits_s1_entry_ppn", width=41),
            "s1_addr_low": Field("io_ptw_resp_bits_s1_addr_low", width=3),
            "s1_ppn_low_0": Field("io_ptw_resp_bits_s1_ppn_low_0", width=3),
            "s1_ppn_low_1": Field("io_ptw_resp_bits_s1_ppn_low_1", width=3),
            "s1_ppn_low_2": Field("io_ptw_resp_bits_s1_ppn_low_2", width=3),
            "s1_ppn_low_3": Field("io_ptw_resp_bits_s1_ppn_low_3", width=3),
            "s1_ppn_low_4": Field("io_ptw_resp_bits_s1_ppn_low_4", width=3),
            "s1_ppn_low_5": Field("io_ptw_resp_bits_s1_ppn_low_5", width=3),
            "s1_ppn_low_6": Field("io_ptw_resp_bits_s1_ppn_low_6", width=3),
            "s1_ppn_low_7": Field("io_ptw_resp_bits_s1_ppn_low_7", width=3),
            "s1_valididx_0": Field("io_ptw_resp_bits_s1_valididx_0", width=1),
            "s1_valididx_1": Field("io_ptw_resp_bits_s1_valididx_1", width=1),
            "s1_valididx_2": Field("io_ptw_resp_bits_s1_valididx_2", width=1),
            "s1_valididx_3": Field("io_ptw_resp_bits_s1_valididx_3", width=1),
            "s1_valididx_4": Field("io_ptw_resp_bits_s1_valididx_4", width=1),
            "s1_valididx_5": Field("io_ptw_resp_bits_s1_valididx_5", width=1),
            "s1_valididx_6": Field("io_ptw_resp_bits_s1_valididx_6", width=1),
            "s1_valididx_7": Field("io_ptw_resp_bits_s1_valididx_7", width=1),
            "s1_pteidx_0": Field("io_ptw_resp_bits_s1_pteidx_0", width=1),
            "s1_pteidx_1": Field("io_ptw_resp_bits_s1_pteidx_1", width=1),
            "s1_pteidx_2": Field("io_ptw_resp_bits_s1_pteidx_2", width=1),
            "s1_pteidx_3": Field("io_ptw_resp_bits_s1_pteidx_3", width=1),
            "s1_pteidx_4": Field("io_ptw_resp_bits_s1_pteidx_4", width=1),
            "s1_pteidx_5": Field("io_ptw_resp_bits_s1_pteidx_5", width=1),
            "s1_pteidx_6": Field("io_ptw_resp_bits_s1_pteidx_6", width=1),
            "s1_pteidx_7": Field("io_ptw_resp_bits_s1_pteidx_7", width=1),
            "s1_pf": Field("io_ptw_resp_bits_s1_pf", width=1),
            "s1_af": Field("io_ptw_resp_bits_s1_af", width=1),
            "s2_entry_tag": Field("io_ptw_resp_bits_s2_entry_tag", width=38),
            "s2_entry_vmid": Field("io_ptw_resp_bits_s2_entry_vmid", width=14),
            "s2_entry_n": Field("io_ptw_resp_bits_s2_entry_n", width=1),
            "s2_entry_pbmt": Field("io_ptw_resp_bits_s2_entry_pbmt", width=2),
            "s2_entry_ppn": Field("io_ptw_resp_bits_s2_entry_ppn", width=38),
            "s2_entry_perm_d": Field("io_ptw_resp_bits_s2_entry_perm_d", width=1),
            "s2_entry_perm_a": Field("io_ptw_resp_bits_s2_entry_perm_a", width=1),
            "s2_entry_perm_x": Field("io_ptw_resp_bits_s2_entry_perm_x", width=1),
            "s2_entry_perm_w": Field("io_ptw_resp_bits_s2_entry_perm_w", width=1),
            "s2_entry_perm_r": Field("io_ptw_resp_bits_s2_entry_perm_r", width=1),
            "s2_entry_level": Field("io_ptw_resp_bits_s2_entry_level", width=2),
            "s2_gpf": Field("io_ptw_resp_bits_s2_gpf", width=1),
            "s2_gaf": Field("io_ptw_resp_bits_s2_gaf", width=1),
            "get_gpa": Field("io_ptw_resp_bits_getGpa", width=1),
            "from_hw_prefetch": Field("io_ptw_resp_bits_fromHwPrefetch", width=1),
        },
        "reset": Field("reset", width=1),
        "query0": _query_schema(0),
        "query1": _query_schema(1),
    }


def output_schema():
    """Schema for every observed (output) channel, grouped by consumer role."""
    return {
        "reply0": _reply_schema(0),
        "reply1": _reply_schema(1),
        "walk0": _walk_schema(0),
        "walk1": _walk_schema(1),
        "protect0": _protect_schema(0),
        "protect1": _protect_schema(1),
        "perf": {
            "perf_0": Field("io_perf_0_value", width=6),
            "perf_1": Field("io_perf_1_value", width=6),
        },
    }


_INPUT_SCHEMA = _input_schema()
_OUTPUT_SCHEMA = output_schema()

_INPUT_CHANNELS = ("config", "fence", "redirect", "rob_pending", "ptw_resp",
                   "query0", "query1")
_REQUIRED_QUERY_CORE = ("vaddr", "fullva", "cmd")


def _field_width(field):
    width = getattr(field, "width", None)
    if not isinstance(width, int):
        raise TypeError(f"schema leaf {field!r} does not declare an integer width")
    return width


def _channel_defaults(channel):
    return {name: 0 for name in _INPUT_SCHEMA[channel]}


def _validate_field(channel, name, value, field):
    """Validate one unsigned value against the declared port width."""
    try:
        ivalue = operator.index(value)
    except TypeError as exc:
        raise TypeError(
            f"{channel}.{name} must be an integer, got {value!r}"
        ) from exc
    width = _field_width(field)
    upper = (1 << width) - 1
    if ivalue < 0 or ivalue > upper:
        raise ValueError(
            f"{channel}.{name}={ivalue} outside {width}-bit unsigned range "
            f"[0, {upper}]"
        )
    return ivalue


def _channel_payload(channel, values=None):
    """Return a complete validated channel payload.

    Raises ``KeyError`` on unknown fields and ``ValueError`` on missing
    required query fields or values outside the declared port width.  An
    active query must at least provide ``valid``, ``vaddr``, ``fullva`` and
    ``cmd``; the remaining optional attributes use their documented neutral
    all-zero encoding.
    """
    schema = _INPUT_SCHEMA[channel]
    base = _channel_defaults(channel)
    if values is None:
        return base
    if not isinstance(values, Mapping):
        raise TypeError(f"{channel} payload must be a mapping, got {values!r}")
    unknown = set(values) - set(base)
    if unknown:
        raise KeyError(f"unknown {channel} field(s): {sorted(unknown)}")
    if "valid" in base and "valid" not in values:
        raise ValueError(f"missing required {channel} field(s): ['valid']")
    for key, value in values.items():
        base[key] = _validate_field(channel, key, value, schema[key])
    if channel in ("query0", "query1") and base["valid"] == 1:
        missing = [name for name in _REQUIRED_QUERY_CORE if name not in values]
        if missing:
            raise ValueError(
                f"active {channel} missing required field(s): {missing}"
            )
    return base


def build_inputs(*, reset=0, config=None, fence=None, redirect=None,
                 rob_pending=None, ptw_resp=None, query0=None, query1=None):
    """Build the complete validated per-cycle input shape sent to the DUT."""
    return {
        "reset": _validate_field("input", "reset", reset, _INPUT_SCHEMA["reset"]),
        "config": _channel_payload("config", config),
        "fence": _channel_payload("fence", fence),
        "redirect": _channel_payload("redirect", redirect),
        "rob_pending": _channel_payload("rob_pending", rob_pending),
        "ptw_resp": _channel_payload("ptw_resp", ptw_resp),
        "query0": _channel_payload("query0", query0),
        "query1": _channel_payload("query1", query1),
    }


def _decode(node):
    if hasattr(node, "as_dict"):
        node = node.as_dict()
    if hasattr(node, "as_int"):
        return node.as_int()
    if isinstance(node, dict):
        return {key: _decode(value) for key, value in node.items()}
    if isinstance(node, (list, tuple)):
        return [_decode(value) for value in node]
    return node


def _collect_widths(snapshot, node, schema):
    """Collect leaf widths from a sampled BundleValue using the schema shape."""
    out = {}
    for key, spec in schema.items():
        child = node[key]
        if isinstance(spec, dict):
            out[key] = _collect_widths(snapshot, child, spec)
        else:
            out[key] = int(child.width)
    return out


def _output_widths():
    """Specification widths for every observed output leaf."""
    widths = {}
    for lane in (0, 1):
        widths[f"reply{lane}"] = {
            "valid": 1, "paddr_0": 48, "gpaddr_0": 64, "fullva": 64,
            "pbmt_0": 2, "miss": 1, "is_for_vs_nonleaf_pte": 1,
            "va_need_ext": 1, "is_hyper": 1, "gpf_ld": 1, "gpf_st": 1,
            "pf_ld": 1, "pf_st": 1, "af_ld": 1, "af_st": 1,
        }
        widths[f"walk{lane}"] = {
            "valid": 1, "vpn": 38, "s2xlate": 2, "get_gpa": 1,
            "from_hw_prefetch": 1,
        }
        widths[f"protect{lane}"] = {
            "valid": 1, "addr": 48, "cmd": 3, "pmp_mode": 2,
        }
    widths["perf"] = {"perf_0": 6, "perf_1": 6}
    return widths


def _field_port_name(field):
    for attr in ("name", "source", "port", "path"):
        value = getattr(field, attr, None)
        if isinstance(value, str):
            return value
    raise AttributeError(f"cannot resolve bound port name from {field!r}")


def _use_immediate_input_writes(dut, schema):
    """Make driven input pins take effect immediately before the next edge."""
    for spec in schema.values():
        if isinstance(spec, dict):
            _use_immediate_input_writes(dut, spec)
        else:
            port = getattr(dut, _field_port_name(spec))
            port.AsImmWrite()


class TLB2Ports:
    """Port ownership wrapper around one TLB_2 native DUT.

    ``inputs`` holds every driven pin grouped per producer role, while
    ``outputs`` holds every observed pin grouped per consumer role.  Binding
    validates the specification widths against the generated DUT metadata and
    rejects missing or renamed ports instead of padding them with zeros.
    """

    def __init__(self, dut):
        self.dut = dut
        self.inputs = Bundle.bind(dut, _input_schema(), path="tlb2.inputs")
        self.outputs = Bundle.bind(dut, output_schema(), path="tlb2.outputs")
        _use_immediate_input_writes(dut, _input_schema())

    def sample_all(self):
        """Capture one immutable snapshot of every output channel."""
        return self.outputs.sample()

    def close(self):
        """Release references held by this wrapper."""
        self.inputs = None
        self.outputs = None
        self.dut = None


class TLB2Request:
    """Validated request intent for the next non-reset rising edge."""

    __slots__ = ("payload", "cycle_index", "accepted_lanes", "response")

    def __init__(self, payload):
        self.payload = payload
        self.cycle_index = None
        self.accepted_lanes = []
        self.response = None

    @property
    def accepted(self):
        return self.cycle_index is not None


class TLB2Response(dict):
    """Decoded same-edge output snapshot recording sampled leaf widths.

    Dictionary indexing keeps the decoded channel/field shape while
    ``widths`` stores the actual sampled width of every observed output leaf
    and ``accepted_lanes`` records which query lanes were accepted at this
    rising edge.
    """

    def __init__(self, values, widths, accepted_lanes, cycle_index):
        super().__init__(values)
        self.widths = widths
        self.accepted_lanes = list(accepted_lanes)
        self.cycle_index = cycle_index


class TLB2Env:
    """Single-Execution transaction environment for TLB_2.

    The environment owns one ``XCommClockBackend`` + ``Execution`` pair for the
    whole test so there is a single clock driver.  The public transaction API
    distinguishes four phases:

    * ``send_request`` validates one complete input cycle and queues it;
    * ``accept`` drives the queued cycle at the falling edge and advances one
      non-reset rising edge where active query lanes are accepted;
    * ``response_for``/``receive_response`` return the Reply/Protect/Walk
      snapshot for a lane from the accepted cycle;
    * ``finish`` reconciles offered/responded counts and response widths
      without resetting, stepping or fabricating responses.

    ``cycle`` and ``offer`` are convenience wrappers that perform
    ``send_request`` followed by ``accept``.  Tests never write pins or call
    ``Step`` directly.
    """

    def __init__(self, dut, ut_check=None, *, coverage_enabled=True):
        self.dut = dut
        self.ut_check = ut_check
        self.ports = TLB2Ports(dut)
        self.backend = None
        self.execution = None
        self._exec_context = None
        self._pending = None
        self._last = None
        self._last_widths = None
        self._last_accepted = []
        self.cycle_index = 0
        self.offered = [0, 0]
        self.responded = [0, 0]
        self._widths_checked = False
        self.coverage_enabled = coverage_enabled
        self.coverage_model = None
        self._observer = None
        self._perf_group = None

    async def open(self):
        """Create and enter the single Execution owned by this environment."""
        if self._exec_context is not None:
            return self
        clock = self.dut.GetXClock()
        if hasattr(clock, "HasClockPin") and not clock.HasClockPin(self.dut.clock):
            clock.AddPin(self.dut.clock)
        self.backend = XCommClockBackend(clock)
        coverage = []
        if self.coverage_enabled:
            self.coverage_model = TLB2CoverageModel()
            self._observer = TLB2CoverageObserver(self.coverage_model)
            self._perf_group = bind_perf_group(self.dut, clock=clock)
            coverage = [self._perf_group]
        self._exec_context = Execution(self.backend, coverage=coverage)
        self.execution = await self._exec_context.__aenter__()
        self._drive_idle(reset=0)
        return self

    async def close(self):
        """Leave Execution first, then close the backend (DUT owned outside)."""
        try:
            if self._exec_context is not None:
                await self._exec_context.__aexit__(None, None, None)
        finally:
            self._exec_context = None
            self.execution = None
            if self.backend is not None:
                self.backend.close()
                self.backend = None
            if self.ports is not None:
                self.ports.close()

    def _drive_idle(self, *, reset=0, config=None):
        self.ports.inputs.drive(build_inputs(reset=reset, config=config))

    async def _advance(self, payload):
        await FallingEdge(self.dut.clock)
        self.ports.inputs.drive(payload)
        await RisingEdge(self.dut.clock)
        self.cycle_index += 1
        snapshot = self.ports.outputs.sample()
        widths = _collect_widths(snapshot, snapshot, _OUTPUT_SCHEMA)
        decoded = _decode(snapshot)
        accepted_lanes = self._account(payload, decoded)
        response = TLB2Response(decoded, widths, accepted_lanes,
                                self.cycle_index)
        self._last = response
        self._last_widths = widths
        self._last_accepted = accepted_lanes
        if self._observer is not None:
            self._observer.observe_cycle(payload, decoded, self.cycle_index)
        return response

    async def _step(self, payload):
        return await self._advance(payload)

    def _account(self, payload, decoded):
        accepted_lanes = []
        for lane in (0, 1):
            if not payload["reset"] and payload[f"query{lane}"]["valid"]:
                self.offered[lane] += 1
                accepted_lanes.append(lane)
            if decoded[f"reply{lane}"]["valid"]:
                self.responded[lane] += 1
        return accepted_lanes

    async def reset(self, *, hold_cycles=2, warmup_cycles=2, config=None):
        """Apply asynchronous reset and then drive the mandated warmup idle."""
        if self._pending is not None:
            raise RuntimeError(
                "cannot reset while a request is pending; accept it first")
        hold = build_inputs(reset=1, config=config)
        for _ in range(hold_cycles):
            await self._step(hold)
        warm = build_inputs(reset=0, config=config)
        for _ in range(warmup_cycles):
            await self._step(warm)
        return self._last

    def send_request(self, *, reset=0, config=None, fence=None, redirect=None,
                     rob_pending=None, ptw_resp=None, query0=None, query1=None):
        """Validate and queue one complete input cycle (发出请求)."""
        if self._pending is not None:
            raise RuntimeError(
                "a request is already pending; call accept() first")
        payload = build_inputs(
            reset=reset, config=config, fence=fence, redirect=redirect,
            rob_pending=rob_pending, ptw_resp=ptw_resp,
            query0=query0, query1=query1,
        )
        request = TLB2Request(payload)
        self._pending = request
        return request

    async def accept(self, request=None):
        """Advance one rising edge and accept the queued request (被接受).

        Returns the same-edge ``TLB2Response``.  Active query lanes accepted at
        a non-reset rising edge are listed in ``response.accepted_lanes`` and
        counted in the offered ledger.
        """
        if request is not None and request is not self._pending:
            raise RuntimeError("accept() must be paired with the pending request")
        if self._pending is None:
            raise RuntimeError("no pending request; call send_request() first")
        pending = self._pending
        self._pending = None
        response = await self._advance(pending.payload)
        pending.cycle_index = response.cycle_index
        pending.accepted_lanes = list(response.accepted_lanes)
        pending.response = response
        return response

    async def cycle(self, *, reset=0, config=None, fence=None, redirect=None,
                    rob_pending=None, ptw_resp=None, query0=None, query1=None):
        """Issue and accept one cycle, returning the decoded output snapshot."""
        request = self.send_request(
            reset=reset, config=config, fence=fence, redirect=redirect,
            rob_pending=rob_pending, ptw_resp=ptw_resp,
            query0=query0, query1=query1,
        )
        return await self.accept(request)

    async def offer(self, *, query, config=None, fence=None, redirect=None,
                    rob_pending=None, ptw_resp=None):
        """Drive a single query (``query`` is the complete channel payload)."""
        return await self.cycle(
            config=config, fence=fence, redirect=redirect,
            rob_pending=rob_pending, ptw_resp=ptw_resp, query0=query,
        )

    def response_for(self, lane):
        """Return Reply/Protect/Walk for ``lane`` from the accepted cycle."""
        if lane not in (0, 1):
            raise ValueError(f"lane must be 0 or 1, got {lane!r}")
        if self._last is None:
            raise RuntimeError("no cycle has been accepted yet")
        return {
            "reply": self._last[f"reply{lane}"],
            "protect": self._last[f"protect{lane}"],
            "walk": self._last[f"walk{lane}"],
        }

    def receive_response(self, lane=0):
        """Read the response for ``lane`` without advancing the clock."""
        return self.response_for(lane)

    def last_outputs(self):
        """Return the most recently captured decoded output snapshot."""
        if self._last is None:
            raise RuntimeError("no cycle has been sampled yet")
        return self._last

    def last_widths(self):
        """Return the sampled leaf widths from the most recent cycle."""
        if self._last_widths is None:
            raise RuntimeError("no cycle has been sampled yet")
        return self._last_widths

    def check(self, matrix_id, expected, actual, *, ut_check=None):
        """Compare expected against actual through the shared ut_check path."""
        checker = ut_check if ut_check is not None else self.ut_check
        if checker is None:
            raise RuntimeError("no ut_check checker available")
        checker(matrix_id, expected=expected, actual=actual)

    async def probe_async_reset(self, *, config=None):
        """Assert reset between clock edges and sample outputs immediately.

        The DUT reset is asynchronous/high-active, so valid outputs must clear
        before the next rising edge.  This probe never advances ``cycle_index``
        or fabricates a response record.
        """
        if self._pending is not None:
            raise RuntimeError(
                "cannot probe reset while a request is pending")
        await FallingEdge(self.dut.clock)
        payload = build_inputs(reset=1, config=config)
        self.ports.inputs.drive(payload)
        await CombStable()
        snapshot = self.ports.outputs.sample()
        widths = _collect_widths(snapshot, snapshot, _OUTPUT_SCHEMA)
        decoded = _decode(snapshot)
        response = TLB2Response(decoded, widths, [], self.cycle_index)
        self._last = response
        self._last_widths = widths
        self._last_accepted = []
        if self._observer is not None:
            self._observer.observe_async_reset(decoded)
        return response

    def expected_output_widths(self):
        """Return the specification widths for every observed output leaf."""
        return _output_widths()

    def check_widths(self, ut_check=None, matrix_id="M-PIPE-ALIGN-VALID"):
        """Verify recorded response widths match the specification widths."""
        if self._last is not None:
            actual = self._last.widths
        else:
            snapshot = self.ports.outputs.sample()
            actual = _collect_widths(snapshot, snapshot, _OUTPUT_SCHEMA)
        expected = self.expected_output_widths()
        self.check(matrix_id, expected, actual, ut_check=ut_check)
        self._widths_checked = True
        return actual

    def check_accounting(self, expected_response, actual_response, *,
                         ut_check=None, matrix_id="M-PIPE-ALIGN-VALID"):
        """Compare per-lane offered/responded counts through the checker."""
        self.check(
            matrix_id,
            {"offered": list(expected_response),
             "responded": list(expected_response)},
            {"offered": list(expected_response),
             "responded": list(actual_response)},
            ut_check=ut_check,
        )

    def finish(self, *, ut_check=None, matrix_id=None, check_widths=True):
        """End-of-test check without mutating DUT state or adding responses.

        Verifies the recorded response widths against the specification and
        reconciles offered/responded counts.  It never resets, steps or
        fabricates missing responses.
        """
        if self._pending is not None:
            raise RuntimeError(
                "pending request was never accepted; call accept() before finish()")
        if self._last is None:
            raise RuntimeError(
                "no cycle was accepted; cannot finish an empty transaction log")
        resolved_matrix = matrix_id or "M-PIPE-ALIGN-VALID"
        if check_widths and not self._widths_checked:
            self.check_widths(ut_check=ut_check, matrix_id=resolved_matrix)
        if self.offered != self.responded:
            self.check_accounting(self.offered, self.responded,
                                  ut_check=ut_check,
                                  matrix_id=resolved_matrix)
        return {"offered": list(self.offered),
                "responded": list(self.responded)}


__all__ = [
    "TLB2Env",
    "TLB2Ports",
    "TLB2Request",
    "TLB2Response",
    "build_inputs",
    "output_schema",
]
