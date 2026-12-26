"""Transaction environment for the TLB DUT.

Responsibilities and ownership:

- ``TlbEnv`` is the only owner of the timing input pins.  It binds every input
  through one ``Bundle`` and drives it from a single state dictionary.  Tests
  call the transaction methods instead of touching physical pins.
- ``clock`` belongs to ``XCommClockBackend`` / ``Execution``; it is validated
  for direction and width but never driven by the input bundle.
- All observable outputs are bound once through one ``Bundle`` and sampled at
  the rising-edge monitor path.  The same immutable snapshot is used for
  comparison and functional coverage sampling.
- ``TlbResponse`` keeps the decoded integer fields together with the actual
  sampled bit widths.  Widths are checked against the specification in
  ``check_widths``; the binding itself does not freeze the current widths so a
  trimmed output still binds and a restored output is sampled automatically.

Public transaction API (``TlbEnv``):

- ``offer_query`` / ``submit_query`` records a validated query as *offered*.
  It does not advance the clock; it only validates required fields, value
  ranges, address-view consistency and unknown keys.
- ``wait_response`` advances the environment-owned timing to the sampling edge.
  The DUT has no request ``ready``: a query offered with ``req_valid=1`` and
  ``reset=0`` is *accepted* at that edge, and its registered result is
  *responded* in the same snapshot (the spec's ``t+1`` result bus).
- ``compare`` settles one responded transaction against an independent
  ``TlbExpectation`` whose widths stay at specification precision, never the
  sampled output widths recorded in ``TlbResponse.widths``.
- ``finish`` checks that no offered request is still unaccepted and no
  accepted response remains without comparison; only then are transactions
  marked *finished*.
- ``send_query`` is the one-cycle convenience wrapper over offer + response.
  Tests never touch physical pins and never issue their own ``Step`` inside
  the ``Execution``.

Timing reference (``TLB/component_spec.md#时序与状态``):

- Inputs driven before a rising edge ``t`` are sampled at that edge.
- The result bus ``io_requestor_0_resp_*`` and walk request
  ``io_ptw_req_0_*`` visible in the following cycle correspond to that sampled
  query.
- ``io_perf_0/1_value`` are delayed by two edges.
- ``io_csr_*`` and ``io_sfence_*`` pass through two-stage delay registers and
  must stay stable at least two cycles before their effect is used.
"""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field

from toffee import (
    Bundle,
    Execution,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    Scoreboard,
    XCommClockBackend,
)

from suites.memblock.mmu.testbenches.tlb.env.ucagent.coverage import TlbCoverage


class TlbEnvError(RuntimeError):
    """Raised when the environment binding or transaction contract is invalid."""


# ---------------------------------------------------------------------------
# Port specification (TLB/component_spec.md appendix A, TLB/rtl/TLB.sv:46-160)
# ---------------------------------------------------------------------------

_ONE_BIT_INPUTS = (
    "reset",
    "io_sfence_valid",
    "io_sfence_bits_rs1",
    "io_sfence_bits_rs2",
    "io_sfence_bits_hv",
    "io_sfence_bits_hg",
    "io_csr_satp_changed",
    "io_csr_vsatp_changed",
    "io_csr_hgatp_changed",
    "io_csr_mbmc_BME",
    "io_csr_mbmc_CMODE",
    "io_csr_priv_mxr",
    "io_csr_priv_sum",
    "io_csr_priv_vmxr",
    "io_csr_priv_vsum",
    "io_csr_priv_virt",
    "io_csr_priv_virtChanged",
    "io_csr_priv_fenceVirt",
    "io_csr_priv_spvp",
    "io_csr_pfRefresh_enable",
    "io_requestor_0_req_valid",
    "io_flushPipe_0",
    "io_ptw_resp_valid",
    "io_ptw_resp_bits_s1_entry_n",
    "io_ptw_resp_bits_s1_entry_perm_d",
    "io_ptw_resp_bits_s1_entry_perm_a",
    "io_ptw_resp_bits_s1_entry_perm_g",
    "io_ptw_resp_bits_s1_entry_perm_u",
    "io_ptw_resp_bits_s1_entry_perm_x",
    "io_ptw_resp_bits_s1_entry_perm_w",
    "io_ptw_resp_bits_s1_entry_perm_r",
    "io_ptw_resp_bits_s1_entry_v",
    "io_ptw_resp_bits_s1_pf",
    "io_ptw_resp_bits_s1_af",
    "io_ptw_resp_bits_s2_entry_n",
    "io_ptw_resp_bits_s2_entry_perm_d",
    "io_ptw_resp_bits_s2_entry_perm_a",
    "io_ptw_resp_bits_s2_entry_perm_x",
    "io_ptw_resp_bits_s2_entry_perm_w",
    "io_ptw_resp_bits_s2_entry_perm_r",
    "io_ptw_resp_bits_s2_gpf",
    "io_ptw_resp_bits_s2_gaf",
    "io_ptw_resp_bits_getGpa",
    "io_ptw_resp_bits_fromHwPrefetch",
) + tuple(f"io_ptw_resp_bits_s1_valididx_{i}" for i in range(8)) + tuple(
    f"io_ptw_resp_bits_s1_pteidx_{i}" for i in range(8)
)

_INPUT_WIDTHS = {
    "reset": 1,
    "io_sfence_valid": 1,
    "io_sfence_bits_rs1": 1,
    "io_sfence_bits_rs2": 1,
    "io_sfence_bits_addr": 50,
    "io_sfence_bits_id": 16,
    "io_sfence_bits_hv": 1,
    "io_sfence_bits_hg": 1,
    "io_csr_satp_mode": 4,
    "io_csr_satp_asid": 16,
    "io_csr_satp_changed": 1,
    "io_csr_vsatp_mode": 4,
    "io_csr_vsatp_asid": 16,
    "io_csr_vsatp_changed": 1,
    "io_csr_hgatp_mode": 4,
    "io_csr_hgatp_vmid": 16,
    "io_csr_hgatp_changed": 1,
    "io_csr_mbmc_BME": 1,
    "io_csr_mbmc_CMODE": 1,
    "io_csr_priv_mxr": 1,
    "io_csr_priv_sum": 1,
    "io_csr_priv_vmxr": 1,
    "io_csr_priv_vsum": 1,
    "io_csr_priv_virt": 1,
    "io_csr_priv_virtChanged": 1,
    "io_csr_priv_fenceVirt": 1,
    "io_csr_priv_spvp": 1,
    "io_csr_priv_imode": 2,
    "io_csr_priv_dmode": 2,
    "io_csr_pfRefresh_enable": 1,
    "io_csr_pmm_mseccfg": 2,
    "io_csr_pmm_menvcfg": 2,
    "io_csr_pmm_henvcfg": 2,
    "io_csr_pmm_hstatus": 2,
    "io_csr_pmm_senvcfg": 2,
    "io_requestor_0_req_valid": 1,
    "io_requestor_0_req_bits_vaddr": 50,
    "io_requestor_0_req_bits_fullva": 64,
    "io_flushPipe_0": 1,
    "io_ptw_resp_valid": 1,
    "io_ptw_resp_bits_s2xlate": 2,
    "io_ptw_resp_bits_s1_entry_tag": 35,
    "io_ptw_resp_bits_s1_entry_asid": 16,
    "io_ptw_resp_bits_s1_entry_vmid": 14,
    "io_ptw_resp_bits_s1_entry_n": 1,
    "io_ptw_resp_bits_s1_entry_pbmt": 2,
    "io_ptw_resp_bits_s1_entry_level": 2,
    "io_ptw_resp_bits_s1_entry_v": 1,
    "io_ptw_resp_bits_s1_entry_ppn": 41,
    "io_ptw_resp_bits_s1_addr_low": 3,
    "io_ptw_resp_bits_s1_pf": 1,
    "io_ptw_resp_bits_s1_af": 1,
    "io_ptw_resp_bits_s2_entry_tag": 38,
    "io_ptw_resp_bits_s2_entry_vmid": 14,
    "io_ptw_resp_bits_s2_entry_n": 1,
    "io_ptw_resp_bits_s2_entry_pbmt": 2,
    "io_ptw_resp_bits_s2_entry_ppn": 38,
    "io_ptw_resp_bits_s2_entry_perm_d": 1,
    "io_ptw_resp_bits_s2_entry_perm_a": 1,
    "io_ptw_resp_bits_s2_entry_perm_x": 1,
    "io_ptw_resp_bits_s2_entry_perm_w": 1,
    "io_ptw_resp_bits_s2_entry_perm_r": 1,
    "io_ptw_resp_bits_s2_entry_level": 2,
    "io_ptw_resp_bits_s2_gpf": 1,
    "io_ptw_resp_bits_s2_gaf": 1,
    "io_ptw_resp_bits_getGpa": 1,
    "io_ptw_resp_bits_fromHwPrefetch": 1,
}
_INPUT_WIDTHS.update({name: 1 for name in _ONE_BIT_INPUTS})
_INPUT_WIDTHS.update(
    {f"io_ptw_resp_bits_s1_ppn_low_{i}": 3 for i in range(8)}
)
_INPUT_WIDTHS.update(
    {f"io_ptw_resp_bits_s1_valididx_{i}": 1 for i in range(8)}
)
_INPUT_WIDTHS.update(
    {f"io_ptw_resp_bits_s1_pteidx_{i}": 1 for i in range(8)}
)

_OUTPUT_WIDTHS = {
    "io_requestor_0_resp_bits_paddr_0": 48,
    "io_requestor_0_resp_bits_gpaddr_0": 64,
    "io_requestor_0_resp_bits_pbmt_0": 2,
    "io_requestor_0_resp_bits_miss": 1,
    "io_requestor_0_resp_bits_isForVSnonLeafPTE": 1,
    "io_requestor_0_resp_bits_excp_0_gpf_instr": 1,
    "io_requestor_0_resp_bits_excp_0_pf_instr": 1,
    "io_requestor_0_resp_bits_excp_0_af_instr": 1,
    "io_ptw_req_0_valid": 1,
    "io_ptw_req_0_bits_vpn": 38,
    "io_ptw_req_0_bits_s2xlate": 2,
    "io_ptw_req_0_bits_getGpa": 1,
    "io_perf_0_value": 6,
    "io_perf_1_value": 6,
}

CLOCK_PORT = "clock"
INPUT_WIDTHS = _INPUT_WIDTHS
OUTPUT_WIDTHS = _OUTPUT_WIDTHS
ALL_PORT_WIDTHS = {**INPUT_WIDTHS, CLOCK_PORT: 1, **OUTPUT_WIDTHS}
PORT_DIRECTIONS = {
    **{name: "input" for name in INPUT_WIDTHS},
    CLOCK_PORT: "input",
    **{name: "output" for name in OUTPUT_WIDTHS},
}

# Inputs driven by TlbEnv; ``clock`` is owned by XCommClockBackend.
TIMING_INPUTS = tuple(sorted(INPUT_WIDTHS))
OUTPUTS = tuple(sorted(OUTPUT_WIDTHS))

_CSR_FIELDS = tuple(
    name
    for name in TIMING_INPUTS
    if name.startswith("io_csr_") or name.startswith("io_sfence_")
)


def _parse_port_metadata(raw):
    """Flatten Picker hierarchical port metadata into ``name -> {direction,width}``.

    Picker nests port names as a tree; joined path segments reproduce the
    flattened pin name.  Scalar ports carry ``High < Low`` (``High=-1, Low=0``)
    and are one bit wide; vector ports use ``High - Low + 1``.
    """
    try:
        decoded = json.loads(raw)
    except Exception as exc:
        raise TlbEnvError(f"Picker port metadata is not valid JSON: {exc}") from exc
    found = {}

    def walk(node, path):
        if not isinstance(node, dict):
            return
        if "Pin" in node:
            name = "_".join(path)
            high = int(node.get("High", 0))
            low = int(node.get("Low", 0))
            width = 1 if high < low else high - low + 1
            found[name] = {"direction": str(node["Pin"]), "width": width}
            return
        for key, value in node.items():
            if key == "Pin":
                continue
            walk(value, path + [str(key)])

    walk(decoded, [])
    return found


def _validate_port_metadata(dut):
    """Cross-check schema against Picker metadata and live XData metadata.

    Missing metadata entries, missing pins or direction mismatches are hard
    errors.  Width mismatches are recorded separately so a compliant-width
    binding path is not blocked by a trimmed output; ``check_widths`` reports
    them as an independent port check.
    """
    raw = None
    try:
        if hasattr(dut, "xcfg") and dut.xcfg is not None:
            raw = dut.xcfg.Metadata("ports")
    except Exception as exc:  # pragma: no cover - defensive diagnostic
        raise TlbEnvError(f"failed to read Picker port metadata: {exc}") from exc

    if not raw:
        raise TlbEnvError("Picker port metadata is missing (dut.xcfg.Metadata('ports'))")
    metadata = _parse_port_metadata(raw)
    missing_meta = [name for name in ALL_PORT_WIDTHS if name not in metadata]
    if missing_meta:
        raise TlbEnvError(
            "ports missing from Picker metadata: " + ", ".join(sorted(missing_meta))
        )

    actual_widths = {}
    direction_errors = []
    missing_pins = []
    for name, expected_direction in PORT_DIRECTIONS.items():
        entry = metadata[name]
        meta_direction = entry["direction"]
        if meta_direction != expected_direction:
            direction_errors.append(
                f"{name}: metadata direction {meta_direction!r} != {expected_direction!r}"
            )
        pin = getattr(dut, name, None)
        if pin is None:
            missing_pins.append(name)
            continue
        is_in = bool(pin.IsInIO())
        is_out = bool(pin.IsOutIO())
        if expected_direction == "input" and not is_in:
            direction_errors.append(
                f"{name}: expected input, IsInIO={is_in} IsOutIO={is_out}"
            )
        elif expected_direction == "output" and not is_out:
            direction_errors.append(
                f"{name}: expected output, IsInIO={is_in} IsOutIO={is_out}"
            )
        actual_widths[name] = entry["width"]
    if missing_pins:
        raise TlbEnvError("DUT pins missing: " + ", ".join(sorted(missing_pins)))
    if direction_errors:
        raise TlbEnvError("port direction mismatch: " + "; ".join(direction_errors))
    return actual_widths


@dataclass(frozen=True)
class TlbResponse:
    """Immutable observation of one evaluated cycle.

    ``widths`` records the actual sampled width of each output in this run; it
    is never used as the precision of an independent expectation.
    """

    cycle: int
    tick: int
    req_valid: bool
    values: dict = field(default_factory=dict)
    widths: dict = field(default_factory=dict)
    snapshot: object = None


def _require_int(name, value, width):
    if isinstance(value, bool):
        value = int(value)
    if type(value) is not int:
        raise TlbEnvError(f"{name}: expected int value, got {value!r}")
    if not 0 <= value < (1 << width):
        raise TlbEnvError(f"{name}: value {value:#x} out of range for {width} bits")
    return value


@dataclass(frozen=True)
class TlbQuery:
    """Validated legal query request (the payload offered to the DUT).

    Legal producer domain from ``TLB/component_spec.md#P-QUERY``: ``vaddr`` is
    50 bits, ``fullva`` is 64 bits, and the two address views must agree on the
    low 50 bits (``vaddr == fullva[49:0]``).
    """

    vaddr: int
    fullva: int

    def __post_init__(self):
        vaddr = _require_int("vaddr", self.vaddr, 50)
        fullva = _require_int("fullva", self.fullva, 64)
        if vaddr != (fullva & ((1 << 50) - 1)):
            raise TlbEnvError(
                "vaddr/fullva address view mismatch: "
                f"vaddr={vaddr:#x} fullva[49:0]={fullva & ((1 << 50) - 1):#x}"
            )
        object.__setattr__(self, "vaddr", vaddr)
        object.__setattr__(self, "fullva", fullva)

    @classmethod
    def from_mapping(cls, fields):
        """Build a query from a mapping, rejecting unknown or missing keys."""
        if isinstance(fields, cls):
            return fields
        if not isinstance(fields, Mapping):
            raise TlbEnvError(
                f"query must be a TlbQuery or mapping, got {type(fields).__name__}"
            )
        unknown = set(fields) - {"vaddr", "fullva"}
        if unknown:
            raise TlbEnvError("unknown query fields: " + ", ".join(sorted(unknown)))
        missing = {"vaddr", "fullva"} - set(fields)
        if missing:
            raise TlbEnvError(
                "missing required query fields: " + ", ".join(sorted(missing))
            )
        return cls(vaddr=fields["vaddr"], fullva=fields["fullva"])


@dataclass(frozen=True)
class TlbExpectation:
    """Independent expected result at specification precision.

    Values are validated against ``OUTPUT_WIDTHS`` (the specification widths),
    never against the sampled widths of a particular response.  A partial
    expectation constrains only the listed fields; unlisted fields remain
    explicitly unspecified rather than being filled from DUT output.
    """

    values: dict
    spec_widths: dict

    @classmethod
    def from_fields(cls, fields, *, require_complete=False):
        if isinstance(fields, cls):
            expectation = fields
        else:
            if not isinstance(fields, Mapping):
                raise TlbEnvError(
                    f"expected must be a mapping, got {type(fields).__name__}"
                )
            unknown = set(fields) - set(OUTPUTS)
            if unknown:
                raise TlbEnvError(
                    "unknown expected fields: " + ", ".join(sorted(unknown))
                )
            if not fields:
                raise TlbEnvError("expected fields must not be empty")
            values = {}
            widths = {}
            for name, value in fields.items():
                width = OUTPUT_WIDTHS[name]
                values[name] = _require_int(name, value, width)
                widths[name] = width
            expectation = cls(values=values, spec_widths=widths)
        if require_complete:
            missing = set(OUTPUTS) - set(expectation.values)
            if missing:
                raise TlbEnvError(
                    "missing expected fields: " + ", ".join(sorted(missing))
                )
        return expectation


@dataclass
class TlbTransaction:
    """Handle distinguishing offered, accepted, responded and finished."""

    transaction_id: int
    query: TlbQuery
    offered_cycle: int
    accepted: bool = False
    accepted_cycle: int | None = None
    response: TlbResponse | None = None
    response_cycle: int | None = None
    compared: bool = False
    finished: bool = False
    cancelled: bool = False

    @property
    def state(self):
        if self.finished:
            return "finished"
        if self.response is not None:
            return "responded"
        if self.accepted:
            return "accepted"
        return "offered"

    @property
    def offered(self):
        return True

    @property
    def responded(self):
        return self.response is not None

    @property
    def outstanding(self):
        return not (self.finished or self.cancelled)


# Minimal legal transaction and independent fixed-answer criterion from
# ``docs/spec/verification/TLB.md`` (S-ENV-SAMPLE / M-PRE-NOTRANS) and
# ``TLB/component_spec.md#P-QUERY`` / ``#P-LOOKUP``.  Bare root mode 0 with
# non-virtual supervisor fetch (imode=1) disables translation; the expectation
# below uses only the specification, not DUT output or the optional model.
MINIMAL_LEGAL_CONFIG = {"io_csr_priv_imode": 1}
MINIMAL_LEGAL_VADDR = 0x0000_1234_5678


def minimal_legal_query(vaddr=MINIMAL_LEGAL_VADDR):
    """Return the minimal legal query (translation-disabled fetch)."""
    vaddr = _require_int("vaddr", vaddr, 50)
    return TlbQuery(vaddr=vaddr, fullva=vaddr)


def minimal_legal_expectation(query):
    """Independent fixed-answer criterion for the minimal legal transaction.

    With translation disabled (bare root mode 0, non-virtual, imode != 3) the
    confirmed specification requires ``paddr_0 = vaddr[47:0]``, ``pbmt_0 = 0``,
    no PF/GPF/AF, ``miss = 0`` and no walk request.  No DUT output or model is
    read to build these values.
    """
    query = TlbQuery.from_mapping(query) if not isinstance(query, TlbQuery) else query
    fields = {
        "io_requestor_0_resp_bits_paddr_0": query.vaddr & ((1 << 48) - 1),
        "io_requestor_0_resp_bits_pbmt_0": 0,
        "io_requestor_0_resp_bits_miss": 0,
        "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
        "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
        "io_requestor_0_resp_bits_excp_0_af_instr": 0,
        "io_ptw_req_0_valid": 0,
    }
    return TlbExpectation.from_fields(fields)


_MISSING = object()


class TlbEnv:
    """Single-driver transaction environment for one TLB native DUT."""

    def __init__(self, dut, *, coverage=None, ut_check=None):
        self.dut = dut
        self.ut_check = ut_check
        self.metadata_widths = _validate_port_metadata(dut)

        self.clock = getattr(dut, CLOCK_PORT)
        if self.metadata_widths[CLOCK_PORT] != 1:
            raise TlbEnvError(
                f"clock width {self.metadata_widths[CLOCK_PORT]} != 1"
            )

        self.inputs = Bundle(
            reset=dut.reset,
            io_sfence_valid=dut.io_sfence_valid,
            io_sfence_bits_rs1=dut.io_sfence_bits_rs1,
            io_sfence_bits_rs2=dut.io_sfence_bits_rs2,
            io_sfence_bits_addr=dut.io_sfence_bits_addr,
            io_sfence_bits_id=dut.io_sfence_bits_id,
            io_sfence_bits_hv=dut.io_sfence_bits_hv,
            io_sfence_bits_hg=dut.io_sfence_bits_hg,
            io_csr_satp_mode=dut.io_csr_satp_mode,
            io_csr_satp_asid=dut.io_csr_satp_asid,
            io_csr_satp_changed=dut.io_csr_satp_changed,
            io_csr_vsatp_mode=dut.io_csr_vsatp_mode,
            io_csr_vsatp_asid=dut.io_csr_vsatp_asid,
            io_csr_vsatp_changed=dut.io_csr_vsatp_changed,
            io_csr_hgatp_mode=dut.io_csr_hgatp_mode,
            io_csr_hgatp_vmid=dut.io_csr_hgatp_vmid,
            io_csr_hgatp_changed=dut.io_csr_hgatp_changed,
            io_csr_mbmc_BME=dut.io_csr_mbmc_BME,
            io_csr_mbmc_CMODE=dut.io_csr_mbmc_CMODE,
            io_csr_priv_mxr=dut.io_csr_priv_mxr,
            io_csr_priv_sum=dut.io_csr_priv_sum,
            io_csr_priv_vmxr=dut.io_csr_priv_vmxr,
            io_csr_priv_vsum=dut.io_csr_priv_vsum,
            io_csr_priv_virt=dut.io_csr_priv_virt,
            io_csr_priv_virtChanged=dut.io_csr_priv_virtChanged,
            io_csr_priv_fenceVirt=dut.io_csr_priv_fenceVirt,
            io_csr_priv_spvp=dut.io_csr_priv_spvp,
            io_csr_priv_imode=dut.io_csr_priv_imode,
            io_csr_priv_dmode=dut.io_csr_priv_dmode,
            io_csr_pfRefresh_enable=dut.io_csr_pfRefresh_enable,
            io_csr_pmm_mseccfg=dut.io_csr_pmm_mseccfg,
            io_csr_pmm_menvcfg=dut.io_csr_pmm_menvcfg,
            io_csr_pmm_henvcfg=dut.io_csr_pmm_henvcfg,
            io_csr_pmm_hstatus=dut.io_csr_pmm_hstatus,
            io_csr_pmm_senvcfg=dut.io_csr_pmm_senvcfg,
            io_requestor_0_req_valid=dut.io_requestor_0_req_valid,
            io_requestor_0_req_bits_vaddr=dut.io_requestor_0_req_bits_vaddr,
            io_requestor_0_req_bits_fullva=dut.io_requestor_0_req_bits_fullva,
            io_flushPipe_0=dut.io_flushPipe_0,
            io_ptw_resp_valid=dut.io_ptw_resp_valid,
            io_ptw_resp_bits_s2xlate=dut.io_ptw_resp_bits_s2xlate,
            io_ptw_resp_bits_s1_entry_tag=dut.io_ptw_resp_bits_s1_entry_tag,
            io_ptw_resp_bits_s1_entry_asid=dut.io_ptw_resp_bits_s1_entry_asid,
            io_ptw_resp_bits_s1_entry_vmid=dut.io_ptw_resp_bits_s1_entry_vmid,
            io_ptw_resp_bits_s1_entry_n=dut.io_ptw_resp_bits_s1_entry_n,
            io_ptw_resp_bits_s1_entry_pbmt=dut.io_ptw_resp_bits_s1_entry_pbmt,
            io_ptw_resp_bits_s1_entry_perm_d=dut.io_ptw_resp_bits_s1_entry_perm_d,
            io_ptw_resp_bits_s1_entry_perm_a=dut.io_ptw_resp_bits_s1_entry_perm_a,
            io_ptw_resp_bits_s1_entry_perm_g=dut.io_ptw_resp_bits_s1_entry_perm_g,
            io_ptw_resp_bits_s1_entry_perm_u=dut.io_ptw_resp_bits_s1_entry_perm_u,
            io_ptw_resp_bits_s1_entry_perm_x=dut.io_ptw_resp_bits_s1_entry_perm_x,
            io_ptw_resp_bits_s1_entry_perm_w=dut.io_ptw_resp_bits_s1_entry_perm_w,
            io_ptw_resp_bits_s1_entry_perm_r=dut.io_ptw_resp_bits_s1_entry_perm_r,
            io_ptw_resp_bits_s1_entry_level=dut.io_ptw_resp_bits_s1_entry_level,
            io_ptw_resp_bits_s1_entry_v=dut.io_ptw_resp_bits_s1_entry_v,
            io_ptw_resp_bits_s1_entry_ppn=dut.io_ptw_resp_bits_s1_entry_ppn,
            io_ptw_resp_bits_s1_addr_low=dut.io_ptw_resp_bits_s1_addr_low,
            io_ptw_resp_bits_s1_ppn_low_0=dut.io_ptw_resp_bits_s1_ppn_low_0,
            io_ptw_resp_bits_s1_ppn_low_1=dut.io_ptw_resp_bits_s1_ppn_low_1,
            io_ptw_resp_bits_s1_ppn_low_2=dut.io_ptw_resp_bits_s1_ppn_low_2,
            io_ptw_resp_bits_s1_ppn_low_3=dut.io_ptw_resp_bits_s1_ppn_low_3,
            io_ptw_resp_bits_s1_ppn_low_4=dut.io_ptw_resp_bits_s1_ppn_low_4,
            io_ptw_resp_bits_s1_ppn_low_5=dut.io_ptw_resp_bits_s1_ppn_low_5,
            io_ptw_resp_bits_s1_ppn_low_6=dut.io_ptw_resp_bits_s1_ppn_low_6,
            io_ptw_resp_bits_s1_ppn_low_7=dut.io_ptw_resp_bits_s1_ppn_low_7,
            io_ptw_resp_bits_s1_valididx_0=dut.io_ptw_resp_bits_s1_valididx_0,
            io_ptw_resp_bits_s1_valididx_1=dut.io_ptw_resp_bits_s1_valididx_1,
            io_ptw_resp_bits_s1_valididx_2=dut.io_ptw_resp_bits_s1_valididx_2,
            io_ptw_resp_bits_s1_valididx_3=dut.io_ptw_resp_bits_s1_valididx_3,
            io_ptw_resp_bits_s1_valididx_4=dut.io_ptw_resp_bits_s1_valididx_4,
            io_ptw_resp_bits_s1_valididx_5=dut.io_ptw_resp_bits_s1_valididx_5,
            io_ptw_resp_bits_s1_valididx_6=dut.io_ptw_resp_bits_s1_valididx_6,
            io_ptw_resp_bits_s1_valididx_7=dut.io_ptw_resp_bits_s1_valididx_7,
            io_ptw_resp_bits_s1_pteidx_0=dut.io_ptw_resp_bits_s1_pteidx_0,
            io_ptw_resp_bits_s1_pteidx_1=dut.io_ptw_resp_bits_s1_pteidx_1,
            io_ptw_resp_bits_s1_pteidx_2=dut.io_ptw_resp_bits_s1_pteidx_2,
            io_ptw_resp_bits_s1_pteidx_3=dut.io_ptw_resp_bits_s1_pteidx_3,
            io_ptw_resp_bits_s1_pteidx_4=dut.io_ptw_resp_bits_s1_pteidx_4,
            io_ptw_resp_bits_s1_pteidx_5=dut.io_ptw_resp_bits_s1_pteidx_5,
            io_ptw_resp_bits_s1_pteidx_6=dut.io_ptw_resp_bits_s1_pteidx_6,
            io_ptw_resp_bits_s1_pteidx_7=dut.io_ptw_resp_bits_s1_pteidx_7,
            io_ptw_resp_bits_s1_pf=dut.io_ptw_resp_bits_s1_pf,
            io_ptw_resp_bits_s1_af=dut.io_ptw_resp_bits_s1_af,
            io_ptw_resp_bits_s2_entry_tag=dut.io_ptw_resp_bits_s2_entry_tag,
            io_ptw_resp_bits_s2_entry_vmid=dut.io_ptw_resp_bits_s2_entry_vmid,
            io_ptw_resp_bits_s2_entry_n=dut.io_ptw_resp_bits_s2_entry_n,
            io_ptw_resp_bits_s2_entry_pbmt=dut.io_ptw_resp_bits_s2_entry_pbmt,
            io_ptw_resp_bits_s2_entry_ppn=dut.io_ptw_resp_bits_s2_entry_ppn,
            io_ptw_resp_bits_s2_entry_perm_d=dut.io_ptw_resp_bits_s2_entry_perm_d,
            io_ptw_resp_bits_s2_entry_perm_a=dut.io_ptw_resp_bits_s2_entry_perm_a,
            io_ptw_resp_bits_s2_entry_perm_x=dut.io_ptw_resp_bits_s2_entry_perm_x,
            io_ptw_resp_bits_s2_entry_perm_w=dut.io_ptw_resp_bits_s2_entry_perm_w,
            io_ptw_resp_bits_s2_entry_perm_r=dut.io_ptw_resp_bits_s2_entry_perm_r,
            io_ptw_resp_bits_s2_entry_level=dut.io_ptw_resp_bits_s2_entry_level,
            io_ptw_resp_bits_s2_gpf=dut.io_ptw_resp_bits_s2_gpf,
            io_ptw_resp_bits_s2_gaf=dut.io_ptw_resp_bits_s2_gaf,
            io_ptw_resp_bits_getGpa=dut.io_ptw_resp_bits_getGpa,
            io_ptw_resp_bits_fromHwPrefetch=dut.io_ptw_resp_bits_fromHwPrefetch,
        )
        self.outputs = Bundle(
            io_requestor_0_resp_bits_paddr_0=dut.io_requestor_0_resp_bits_paddr_0,
            io_requestor_0_resp_bits_gpaddr_0=dut.io_requestor_0_resp_bits_gpaddr_0,
            io_requestor_0_resp_bits_pbmt_0=dut.io_requestor_0_resp_bits_pbmt_0,
            io_requestor_0_resp_bits_miss=dut.io_requestor_0_resp_bits_miss,
            io_requestor_0_resp_bits_isForVSnonLeafPTE=dut.io_requestor_0_resp_bits_isForVSnonLeafPTE,
            io_requestor_0_resp_bits_excp_0_gpf_instr=dut.io_requestor_0_resp_bits_excp_0_gpf_instr,
            io_requestor_0_resp_bits_excp_0_pf_instr=dut.io_requestor_0_resp_bits_excp_0_pf_instr,
            io_requestor_0_resp_bits_excp_0_af_instr=dut.io_requestor_0_resp_bits_excp_0_af_instr,
            io_ptw_req_0_valid=dut.io_ptw_req_0_valid,
            io_ptw_req_0_bits_vpn=dut.io_ptw_req_0_bits_vpn,
            io_ptw_req_0_bits_s2xlate=dut.io_ptw_req_0_bits_s2xlate,
            io_ptw_req_0_bits_getGpa=dut.io_ptw_req_0_bits_getGpa,
            io_perf_0_value=dut.io_perf_0_value,
            io_perf_1_value=dut.io_perf_1_value,
        )
        self._check_ownership()

        for pin in self.inputs.values():
            pin.AsImmWrite()

        self.coverage = coverage if coverage is not None else TlbCoverage()
        self.scoreboard = Scoreboard("tlb")
        self.monitor = SamplingMonitor(
            RisingEdge(self.clock),
            capture=lambda event: self.outputs.sample(),
            delivery="lossless",
            capacity=4096,
        )

        self._state = {name: 0 for name in TIMING_INPUTS}
        self._cycle = 0
        self._warmup_edges = 0
        self._warmed = False
        self._prev_req_valid = False
        self._prev_perf0 = 0
        self._prev_perf1 = 0
        self._config_change_age = None
        self._backend = None
        self._execution = None
        self._records = []
        self._pending = []
        self._offered = deque()
        self._transactions = []
        self._record_transactions = {}
        self._next_transaction_id = 1

        self.width_mismatches = {}
        self.check_widths_snapshot = {}
        self._record_widths()

    def attach_runtime(self, *, backend=None, execution=None):
        """Record the Execution/backend owned by the root fixture."""
        self._backend = backend
        self._execution = execution

    def _check_ownership(self):
        input_pins = {id(pin) for pin in self.inputs.values()}
        output_pins = {id(pin) for pin in self.outputs.values()}
        if input_pins & output_pins:
            raise TlbEnvError("pins bound as both input and output")
        clock_id = id(self.clock)
        if clock_id in input_pins or clock_id in output_pins:
            raise TlbEnvError("clock pin must be owned exclusively by the clock backend")

    def _record_widths(self):
        mismatches = {}
        for name, spec_width in ALL_PORT_WIDTHS.items():
            actual = self.metadata_widths[name]
            self.check_widths_snapshot[name] = actual
            if actual != spec_width:
                mismatches[name] = (spec_width, actual)
        self.width_mismatches = mismatches

    def check_widths(self):
        """Return and record all spec-width mismatches from the live binding."""
        self._record_widths()
        return dict(self.width_mismatches)

    def assert_widths(self):
        mismatches = self.check_widths()
        if mismatches:
            detail = ", ".join(
                f"{name}: spec={spec} actual={actual}"
                for name, (spec, actual) in sorted(mismatches.items())
            )
            raise TlbEnvError("port width mismatch: " + detail)

    async def _recv_sample(self):
        return await self.monitor.recv()

    def _decode_snapshot(self, snapshot):
        values = {}
        widths = {}
        for name in OUTPUTS:
            word = snapshot[name]
            widths[name] = int(word.width)
            values[name] = int(word.as_int(strict=True))
        return values, widths

    def _make_record(self, transfer, req_valid):
        values, widths = self._decode_snapshot(transfer.value)
        return TlbResponse(
            cycle=self._cycle,
            tick=int(transfer.event.tick),
            req_valid=bool(req_valid),
            values=values,
            widths=widths,
            snapshot=transfer.value,
        )

    # ------------------------------------------------------------------
    # Input driving: the only path that writes the DUT input pins.
    # ------------------------------------------------------------------
    def _validate_updates(self, updates):
        if not updates:
            return
        unknown = set(updates) - set(TIMING_INPUTS)
        if unknown:
            raise TlbEnvError("unknown input fields: " + ", ".join(sorted(unknown)))
        for name, value in updates.items():
            if isinstance(value, bool):
                value = int(value)
            if type(value) is not int:
                raise TlbEnvError(f"{name}: expected int value, got {value!r}")
            width = INPUT_WIDTHS[name]
            if not 0 <= value < (1 << width):
                raise TlbEnvError(
                    f"{name}: value {value:#x} out of range for {width} bits"
                )
            updates[name] = value

    def _apply_updates(self, updates):
        self._validate_updates(updates)
        if not updates:
            return
        if any(name in _CSR_FIELDS for name in updates):
            self._config_change_age = 0
        for name, value in updates.items():
            if isinstance(value, bool):
                value = int(value)
            self._state[name] = value

    async def _edge_with_sample(self):
        await FallingEdge(self.clock)
        self.inputs.drive(self._state)
        await RisingEdge(self.clock)
        return await self._recv_sample()

    async def reset(self, *, warmup_cycles=2, config=None):
        """Assert the active-high reset and load deterministic warmup state."""
        self._state = {name: 0 for name in TIMING_INPUTS}
        if config:
            self._apply_updates(dict(config))
        self._state["reset"] = 1
        self.inputs.drive(self._state)
        await RisingEdge(self.clock)
        await self._recv_sample()
        self._state["reset"] = 0
        self.inputs.drive(self._state)
        warm = max(2, warmup_cycles)
        for _ in range(warm):
            await RisingEdge(self.clock)
            transfer = await self._recv_sample()
            record = self._make_record(
                transfer, self._state["io_requestor_0_req_valid"]
            )
            self._sample_query_interface(record, warmup_phase="warming")
        self._warmup_edges = warm
        self._warmed = True
        self._prev_req_valid = False
        self._prev_perf0 = 0
        self._prev_perf1 = 0
        self._config_change_age = None
        self._cycle = 0
        for tx, _extra in self._offered:
            tx.cancelled = True
            tx.finished = True
        self._offered.clear()

    async def cycle(self, *, updates=None):
        """Drive one cycle: update inputs, wait for the edge, sample outputs."""
        self._apply_updates(dict(updates) if updates else None)
        transfer = await self._edge_with_sample()
        self._cycle += 1
        if self._config_change_age is not None:
            if self._config_change_age < 1:
                self._config_change_age += 1
            else:
                self._config_change_age = 2
        record = self._make_record(
            transfer, bool(self._state["io_requestor_0_req_valid"])
        )
        self._records.append(record)
        self._sample_cycle(record)
        if record.req_valid:
            self._pending.append(record)
        self._prev_req_valid = record.req_valid
        self._prev_perf0 = record.values["io_perf_0_value"] & 1
        self._prev_perf1 = record.values["io_perf_1_value"] & 1
        return record

    def _coerce_query(self, query):
        if isinstance(query, TlbQuery):
            return query
        return TlbQuery.from_mapping(query)

    def make_expectation(self, fields, *, require_complete=False):
        """Validate an independent expectation at specification precision."""
        return TlbExpectation.from_fields(fields, require_complete=require_complete)

    def minimal_legal_query(self, vaddr=MINIMAL_LEGAL_VADDR):
        """Return the minimal legal query for a basic API test."""
        return minimal_legal_query(vaddr)

    def minimal_legal_expectation(self, query):
        """Return the independent fixed-answer criterion for that query."""
        return minimal_legal_expectation(query)

    def offer_query(self, query, *, updates=None):
        """Validate and record one offered query without advancing the clock.

        The returned ``TlbTransaction`` is in the ``offered`` state until
        ``wait_response`` advances the sampling edge.  Extra ``updates`` are
        control fields (fence/CSR/return/flush); query identity and reset are
        rejected here so a request cannot silently override its validated
        payload or be offered during reset.
        """
        query = self._coerce_query(query)
        extra = dict(updates) if updates else {}
        forbidden = {
            "reset",
            "io_requestor_0_req_valid",
            "io_requestor_0_req_bits_vaddr",
            "io_requestor_0_req_bits_fullva",
        }
        conflict = set(extra) & forbidden
        if conflict:
            raise TlbEnvError(
                "query offer cannot override fields: " + ", ".join(sorted(conflict))
            )
        self._validate_updates(extra)
        if self._state.get("reset", 0):
            raise TlbEnvError("cannot offer a query while reset is asserted")
        transaction = TlbTransaction(
            transaction_id=self._next_transaction_id,
            query=query,
            offered_cycle=self._cycle,
        )
        self._next_transaction_id += 1
        self._offered.append((transaction, extra))
        self._transactions.append(transaction)
        return transaction

    def submit_query(self, query, *, updates=None):
        """Alias of ``offer_query`` using the public transaction wording."""
        return self.offer_query(query, updates=updates)

    async def wait_response(self, transaction):
        """Advance the sampling edge for the next offered query.

        The TLB has no request ``ready``; with ``req_valid=1`` and ``reset=0``
        the query is accepted at this rising edge and its registered result is
        returned as the ``t+1`` response snapshot.  Acceptance, response and
        the comparison obligation are recorded on the transaction handle.
        """
        if not isinstance(transaction, TlbTransaction):
            raise TlbEnvError(
                f"wait_response expects a TlbTransaction, got {type(transaction).__name__}"
            )
        if transaction.response is not None:
            raise TlbEnvError(
                f"transaction {transaction.transaction_id} already has a response"
            )
        if transaction.cancelled or transaction.finished:
            raise TlbEnvError(
                f"transaction {transaction.transaction_id} is no longer active"
            )
        if not self._offered or self._offered[0][0] is not transaction:
            raise TlbEnvError(
                "wait_response must consume offered queries in offer order"
            )
        tx, extra = self._offered.popleft()
        payload = {
            "io_requestor_0_req_valid": 1,
            "io_requestor_0_req_bits_vaddr": tx.query.vaddr,
            "io_requestor_0_req_bits_fullva": tx.query.fullva,
        }
        payload.update(extra)
        record = await self.cycle(updates=payload)
        accepted = bool(record.req_valid) and not self._state["reset"]
        tx.accepted = accepted
        if accepted:
            tx.accepted_cycle = record.cycle
            tx.response = record
            tx.response_cycle = record.cycle
            self._record_transactions[id(record)] = tx
        else:
            self._pending = [item for item in self._pending if item is not record]
            tx.cancelled = True
            tx.finished = True
        return record

    async def send_query(self, *, vaddr=_MISSING, fullva=_MISSING, query=None, **updates):
        """Offer one validated query and return its response snapshot.

        This convenience wrapper is equivalent to ``offer_query`` followed by
        ``wait_response``; missing required fields, unknown fields and
        out-of-range values are rejected before any clock edge is advanced.
        """
        if query is not None:
            if vaddr is not _MISSING or fullva is not _MISSING:
                raise TlbEnvError("pass either query or vaddr/fullva, not both")
            validated = self._coerce_query(query)
        else:
            missing = [
                name
                for name, value in (("vaddr", vaddr), ("fullva", fullva))
                if value is _MISSING
            ]
            if missing:
                raise TlbEnvError(
                    "missing required query fields: " + ", ".join(sorted(missing))
                )
            validated = TlbQuery(vaddr=vaddr, fullva=fullva)
        transaction = self.offer_query(validated, updates=updates)
        return await self.wait_response(transaction)

    async def idle_cycle(self, **updates):
        """Advance one cycle with req_valid=0 unless overridden."""
        payload = {"io_requestor_0_req_valid": 0}
        payload.update(updates)
        return await self.cycle(updates=payload)

    # ------------------------------------------------------------------
    # Comparison helper: independent expected vs one immutable snapshot.
    # ------------------------------------------------------------------
    def compare(self, expected, record, *, label=None):
        expectation = self.make_expectation(expected)
        if record is None:
            raise TlbEnvError("compare requires a TlbResponse record")
        actual = {name: record.values[name] for name in expectation.values}
        context = None
        if label is not None:
            try:
                from toffee import CheckContext

                context = CheckContext(transaction_id=label)
            except Exception:
                context = None
        self.scoreboard.check(
            expected=expectation.values, actual=actual, context=context
        )
        self._pending = [item for item in self._pending if item is not record]
        transaction = self._record_transactions.pop(id(record), None)
        if transaction is not None:
            transaction.compared = True
        return actual

    async def finish(self, *, timeout_cycles=0, observe_cycles=0):
        """Verify no offered query is unaccepted and no response lacks comparison."""
        offered_unaccepted = len(self._offered)
        pending_responses = len(self._pending)
        missing_response = [
            tx
            for tx in self._transactions
            if tx.accepted and tx.response is None and not tx.finished
        ]
        if offered_unaccepted or pending_responses or missing_response:
            parts = []
            if offered_unaccepted:
                parts.append(
                    f"{offered_unaccepted} offered query(s) are not yet accepted"
                )
            if pending_responses:
                parts.append(
                    f"{pending_responses} accepted query response(s) remain without comparison"
                )
            if missing_response:
                parts.append(
                    f"{len(missing_response)} accepted transaction(s) have no response"
                )
            raise TlbEnvError("; ".join(parts))
        for tx in self._transactions:
            if tx.cancelled or tx.finished:
                continue
            if tx.response is not None and tx.compared:
                tx.finished = True
        return True

    # ------------------------------------------------------------------
    # Functional coverage sampling on the single observation path.
    # ------------------------------------------------------------------
    def _current_mode(self):
        virt = self._state["io_csr_priv_virt"]
        satp = self._state["io_csr_satp_mode"]
        vsatp = self._state["io_csr_vsatp_mode"]
        hgatp = self._state["io_csr_hgatp_mode"]
        if not virt:
            if satp == 8:
                return "sv39"
            if satp == 9:
                return "sv48"
            return "bare"
        vs_on = vsatp in (8, 9)
        g_on = hgatp in (8, 9)
        if vs_on and g_on:
            return "two_stage"
        if vs_on:
            return "vs"
        if g_on:
            return "g_only"
        return "vs"

    def _sample_query_interface(self, record, *, warmup_phase):
        if record.req_valid:
            req_phase = "back_to_back" if self._prev_req_valid else "single_valid"
        else:
            req_phase = "idle"
        if self._config_change_age is None:
            delay_phase = "stable"
        elif self._config_change_age == 0:
            delay_phase = "changing"
        else:
            delay_phase = "effective"
        self.coverage.sample_query_cycle(req_phase, warmup_phase, delay_phase)

    def _classify_boundary(self, fullva):
        if fullva < (1 << 38):
            return "low"
        sign = (fullva >> 38) & 1
        mask = ((1 << 64) - 1) ^ ((1 << 39) - 1)
        if sign == 0 and (fullva & mask) == 0:
            return "sign_extend_ok"
        if sign == 1 and (fullva & mask) == mask:
            return "sign_extend_ok"
        return "sign_extend_bad"

    def _sample_cycle(self, record):
        warmup_phase = "warmed" if self._warmed else "warming"
        self._sample_query_interface(record, warmup_phase=warmup_phase)

        values = record.values
        perf0 = values["io_perf_0_value"] & 1
        perf1 = values["io_perf_1_value"] & 1
        high = (values["io_perf_0_value"] >> 1) | (values["io_perf_1_value"] >> 1)
        perf0_pattern = (
            "zero"
            if perf0 == 0
            else ("single_pulse" if self._prev_perf0 == 0 else "continuous")
        )
        perf1_pattern = (
            "zero"
            if perf1 == 0
            else ("single_pulse" if self._prev_perf1 == 0 else "continuous")
        )
        self.coverage.sample_perf_cycle(
            perf0, perf1, perf0_pattern, perf1_pattern, high
        )

        if not record.req_valid:
            return

        pf = values["io_requestor_0_resp_bits_excp_0_pf_instr"]
        gpf = values["io_requestor_0_resp_bits_excp_0_gpf_instr"]
        af = values["io_requestor_0_resp_bits_excp_0_af_instr"]
        if pf:
            exception = "pf"
        elif gpf:
            exception = "gpf"
        elif af:
            exception = "af"
        else:
            exception = "none"
        fullva = self._state["io_requestor_0_req_bits_fullva"]
        pre_override = "none"
        if exception != "none":
            gpaddr = values["io_requestor_0_resp_bits_gpaddr_0"]
            if gpaddr == (fullva & ((1 << 51) - 1)):
                pre_override = "gpa_forwarded"
            elif values["io_requestor_0_resp_bits_miss"] == 0:
                pre_override = "miss_cleared"
        self.coverage.sample_precheck(
            self._current_mode(),
            exception,
            values["io_ptw_req_0_bits_s2xlate"],
            self._classify_boundary(fullva),
            pre_override,
            response_valid=True,
        )

        walk_valid = values["io_ptw_req_0_valid"]
        get_gpa = values["io_ptw_req_0_bits_getGpa"]
        if walk_valid or exception != "none":
            if walk_valid and get_gpa:
                walk_event = "get_gpa_request"
            elif walk_valid and exception != "none":
                walk_event = "pre_exception_miss"
            elif walk_valid:
                walk_event = (
                    "g_only_miss"
                    if self._current_mode() == "g_only"
                    else "cold_miss"
                )
            else:
                walk_event = "pre_exception_miss"
            self.coverage.sample_walk_event(
                walk_event,
                walk_valid,
                get_gpa,
                "not_applicable",
            )
