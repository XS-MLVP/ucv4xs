"""Real-port bindings and shared environment for the staged ``Slice_3`` DUT.

The bindings in this module are the single place where transaction field names
are associated with physical Picker ports.  Tests and higher-level components
must use these bundles rather than reaching into ``dut`` attributes directly.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from suites.cache.l2.testbenches.shared.env import IndexedClockBackend as XCommClockBackend
from toffee import (Agent,
    AsyncDriver,
    Bundle,
    ClockCycles,
    Execution,
    ReadyValid,
    ReadyValidMonitor,
    RisingEdge,
    Role,
    SamplingMonitor,
    Scoreboard,
    drive_ready_valid,
)

from suites.cache.l2.testbenches.slice3.model import Slice3ReferenceModel

from .transactions import (
    ARequest,
    ARequestHandle,
    DExpectation,
    DResponse,
    DuplicateSourceError,
    InvalidTransactionStateError,
    OutstandingTransactionsError,
    TransactionLedger,
    TransactionState,
    TransactionValidationError,
    minimal_legal_get,
)


_CHANNEL_SCHEMAS: dict[str, tuple[str, dict[str, str]]] = {
    "a_in": (
        "in",
        {
            "valid": "io_in_a_valid",
            "opcode": "io_in_a_bits_opcode",
            "param": "io_in_a_bits_param",
            "size": "io_in_a_bits_size",
            "source": "io_in_a_bits_source",
            "address": "io_in_a_bits_address",
            "user_reqSource": "io_in_a_bits_user_reqSource",
            "user_alias": "io_in_a_bits_user_alias",
            "user_vaddr": "io_in_a_bits_user_vaddr",
            "user_needHint": "io_in_a_bits_user_needHint",
            "echo_isKeyword": "io_in_a_bits_echo_isKeyword",
            "corrupt": "io_in_a_bits_corrupt",
        },
    ),
    "a_out": ("out", {"ready": "io_in_a_ready"}),
    "b_in": ("in", {"ready": "io_in_b_ready"}),
    "b_out": (
        "out",
        {
            "valid": "io_in_b_valid",
            "opcode": "io_in_b_bits_opcode",
            "param": "io_in_b_bits_param",
            "address": "io_in_b_bits_address",
            "data": "io_in_b_bits_data",
        },
    ),
    "c_in": (
        "in",
        {
            "valid": "io_in_c_valid",
            "opcode": "io_in_c_bits_opcode",
            "param": "io_in_c_bits_param",
            "size": "io_in_c_bits_size",
            "source": "io_in_c_bits_source",
            "address": "io_in_c_bits_address",
            "data": "io_in_c_bits_data",
            "corrupt": "io_in_c_bits_corrupt",
        },
    ),
    "c_out": ("out", {"ready": "io_in_c_ready"}),
    "d_in": ("in", {"ready": "io_in_d_ready"}),
    "d_out": (
        "out",
        {
            "valid": "io_in_d_valid",
            "opcode": "io_in_d_bits_opcode",
            "param": "io_in_d_bits_param",
            "source": "io_in_d_bits_source",
            "sink": "io_in_d_bits_sink",
            "denied": "io_in_d_bits_denied",
            "echo_isKeyword": "io_in_d_bits_echo_isKeyword",
            "data": "io_in_d_bits_data",
            "corrupt": "io_in_d_bits_corrupt",
        },
    ),
    "e_in": (
        "in",
        {
            "valid": "io_in_e_valid",
            "sink": "io_in_e_bits_sink",
        },
    ),
    "l1hint_in": ("in", {"ready": "io_l1Hint_ready"}),
    "l1hint_out": (
        "out",
        {
            "valid": "io_l1Hint_valid",
            "sourceId": "io_l1Hint_bits_sourceId",
            "isKeyword": "io_l1Hint_bits_isKeyword",
            "hasData": "io_l1Hint_bits_hasData",
            "isDcache": "io_l1Hint_bits_isDcache",
        },
    ),
    "prefetch_train_out": (
        "out",
        {
            "valid": "io_prefetch_train_valid",
            "tag": "io_prefetch_train_bits_tag",
            "set": "io_prefetch_train_bits_set",
            "needT": "io_prefetch_train_bits_needT",
            "source": "io_prefetch_train_bits_source",
            "vaddr": "io_prefetch_train_bits_vaddr",
            "hit": "io_prefetch_train_bits_hit",
            "prefetched": "io_prefetch_train_bits_prefetched",
            "pfsource": "io_prefetch_train_bits_pfsource",
            "reqsource": "io_prefetch_train_bits_reqsource",
            "evict_tag": "io_prefetch_train_bits_evict_tag",
            "evict_set": "io_prefetch_train_bits_evict_set",
            "cdp_vpn_train_valid": "io_prefetch_train_bits_cdp_vpn_train_valid",
            "cdp_filter_train_hit": "io_prefetch_train_bits_cdp_filter_train_hit",
            "cdp_filter_train_evict": "io_prefetch_train_bits_cdp_filter_train_evict",
            "is_cdp_train": "io_prefetch_train_bits_is_cdp_train",
            "is_other_train": "io_prefetch_train_bits_is_other_train",
        },
    ),
    "prefetch_req_in": (
        "in",
        {
            "valid": "io_prefetch_req_valid",
            "tag": "io_prefetch_req_bits_tag",
            "set": "io_prefetch_req_bits_set",
            "vaddr": "io_prefetch_req_bits_vaddr",
            "needT": "io_prefetch_req_bits_needT",
            "source": "io_prefetch_req_bits_source",
            "pfSource": "io_prefetch_req_bits_pfSource",
            "cdpPfDepth": "io_prefetch_req_bits_cdpPfDepth",
        },
    ),
    "prefetch_req_out": ("out", {"ready": "io_prefetch_req_ready"}),
    "prefetch_resp_in": ("in", {"ready": "io_prefetch_resp_ready"}),
    "prefetch_resp_out": ("out", {"valid": "io_prefetch_resp_valid"}),
    "status_out": (
        "out",
        {
            "dataRefill_valid": "io_dataRefill_valid",
            "dataRefill_latency": "io_dataRefill_bits_latency",
            "error_valid": "io_error_valid",
            "error_bits_valid": "io_error_bits_valid",
            "error_bits_address": "io_error_bits_address",
            "l2Miss": "io_l2Miss",
            "perf_0": "io_perf_0_value",
            "perf_1": "io_perf_1_value",
            "perf_3": "io_perf_3_value",
            "perf_4": "io_perf_4_value",
            "perf_5": "io_perf_5_value",
            "perf_6": "io_perf_6_value",
            "perf_7": "io_perf_7_value",
            "perf_8": "io_perf_8_value",
            "perf_9": "io_perf_9_value",
            "perf_10": "io_perf_10_value",
            "perf_11": "io_perf_11_value",
            "perf_12": "io_perf_12_value",
            "perf_13": "io_perf_13_value",
            "perf_14": "io_perf_14_value",
            "perf_15": "io_perf_15_value",
            "perf_16": "io_perf_16_value",
        },
    ),
    "tx_req_in": ("in", {"ready": "io_out_tx_req_ready"}),
    "tx_req_out": (
        "out",
        {
            "valid": "io_out_tx_req_valid",
            "qos": "io_out_tx_req_bits_qos",
            "txnID": "io_out_tx_req_bits_txnID",
            "returnNID": "io_out_tx_req_bits_returnNID",
            "stashNIDValid": "io_out_tx_req_bits_stashNIDValid",
            "returnTxnID": "io_out_tx_req_bits_returnTxnID",
            "opcode": "io_out_tx_req_bits_opcode",
            "addr": "io_out_tx_req_bits_addr",
            "ns": "io_out_tx_req_bits_ns",
            "likelyshared": "io_out_tx_req_bits_likelyshared",
            "allowRetry": "io_out_tx_req_bits_allowRetry",
            "order": "io_out_tx_req_bits_order",
            "pCrdType": "io_out_tx_req_bits_pCrdType",
            "memAttr_allocate": "io_out_tx_req_bits_memAttr_allocate",
            "memAttr_cacheable": "io_out_tx_req_bits_memAttr_cacheable",
            "memAttr_device": "io_out_tx_req_bits_memAttr_device",
            "memAttr_ewa": "io_out_tx_req_bits_memAttr_ewa",
            "snpAttr": "io_out_tx_req_bits_snpAttr",
            "lpIDWithPadding": "io_out_tx_req_bits_lpIDWithPadding",
            "snoopMe": "io_out_tx_req_bits_snoopMe",
            "expCompAck": "io_out_tx_req_bits_expCompAck",
            "tagOp": "io_out_tx_req_bits_tagOp",
            "traceTag": "io_out_tx_req_bits_traceTag",
            "mpam_perfMonGroup": "io_out_tx_req_bits_mpam_perfMonGroup",
            "mpam_partID": "io_out_tx_req_bits_mpam_partID",
            "mpam_mpamNS": "io_out_tx_req_bits_mpam_mpamNS",
            "rsvdc": "io_out_tx_req_bits_rsvdc",
        },
    ),
    "tx_rsp_in": ("in", {"ready": "io_out_tx_rsp_ready"}),
    "tx_rsp_out": (
        "out",
        {
            "valid": "io_out_tx_rsp_valid",
            "qos": "io_out_tx_rsp_bits_qos",
            "tgtID": "io_out_tx_rsp_bits_tgtID",
            "txnID": "io_out_tx_rsp_bits_txnID",
            "opcode": "io_out_tx_rsp_bits_opcode",
            "respErr": "io_out_tx_rsp_bits_respErr",
            "resp": "io_out_tx_rsp_bits_resp",
            "fwdState": "io_out_tx_rsp_bits_fwdState",
            "cBusy": "io_out_tx_rsp_bits_cBusy",
            "dbID": "io_out_tx_rsp_bits_dbID",
            "pCrdType": "io_out_tx_rsp_bits_pCrdType",
            "tagOp": "io_out_tx_rsp_bits_tagOp",
            "traceTag": "io_out_tx_rsp_bits_traceTag",
        },
    ),
    "tx_dat_in": ("in", {"ready": "io_out_tx_dat_ready"}),
    "tx_dat_out": (
        "out",
        {
            "valid": "io_out_tx_dat_valid",
            "tgtID": "io_out_tx_dat_bits_tgtID",
            "txnID": "io_out_tx_dat_bits_txnID",
            "homeNID": "io_out_tx_dat_bits_homeNID",
            "opcode": "io_out_tx_dat_bits_opcode",
            "respErr": "io_out_tx_dat_bits_respErr",
            "resp": "io_out_tx_dat_bits_resp",
            "dataSource": "io_out_tx_dat_bits_dataSource",
            "dbID": "io_out_tx_dat_bits_dbID",
            "ccID": "io_out_tx_dat_bits_ccID",
            "dataID": "io_out_tx_dat_bits_dataID",
            "traceTag": "io_out_tx_dat_bits_traceTag",
            "be": "io_out_tx_dat_bits_be",
            "data": "io_out_tx_dat_bits_data",
            "dataCheck": "io_out_tx_dat_bits_dataCheck",
            "poison": "io_out_tx_dat_bits_poison",
        },
    ),
    "rx_rsp_in": (
        "in",
        {
            "valid": "io_out_rx_rsp_valid",
            "srcID": "io_out_rx_rsp_bits_srcID",
            "txnID": "io_out_rx_rsp_bits_txnID",
            "opcode": "io_out_rx_rsp_bits_opcode",
            "respErr": "io_out_rx_rsp_bits_respErr",
            "resp": "io_out_rx_rsp_bits_resp",
            "dbID": "io_out_rx_rsp_bits_dbID",
            "pCrdType": "io_out_rx_rsp_bits_pCrdType",
            "traceTag": "io_out_rx_rsp_bits_traceTag",
        },
    ),
    "rx_dat_in": (
        "in",
        {
            "valid": "io_out_rx_dat_valid",
            "txnID": "io_out_rx_dat_bits_txnID",
            "homeNID": "io_out_rx_dat_bits_homeNID",
            "opcode": "io_out_rx_dat_bits_opcode",
            "respErr": "io_out_rx_dat_bits_respErr",
            "resp": "io_out_rx_dat_bits_resp",
            "dbID": "io_out_rx_dat_bits_dbID",
            "dataID": "io_out_rx_dat_bits_dataID",
            "traceTag": "io_out_rx_dat_bits_traceTag",
            "data": "io_out_rx_dat_bits_data",
            "dataCheck": "io_out_rx_dat_bits_dataCheck",
            "poison": "io_out_rx_dat_bits_poison",
        },
    ),
    "rx_snp_in": (
        "in",
        {
            "valid": "io_out_rx_snp_valid",
            "qos": "io_out_rx_snp_bits_qos",
            "srcID": "io_out_rx_snp_bits_srcID",
            "txnID": "io_out_rx_snp_bits_txnID",
            "fwdNID": "io_out_rx_snp_bits_fwdNID",
            "fwdTxnID": "io_out_rx_snp_bits_fwdTxnID",
            "opcode": "io_out_rx_snp_bits_opcode",
            "addr": "io_out_rx_snp_bits_addr",
            "ns": "io_out_rx_snp_bits_ns",
            "doNotGoToSD": "io_out_rx_snp_bits_doNotGoToSD",
            "retToSrc": "io_out_rx_snp_bits_retToSrc",
            "traceTag": "io_out_rx_snp_bits_traceTag",
            "mpam_perfMonGroup": "io_out_rx_snp_bits_mpam_perfMonGroup",
            "mpam_partID": "io_out_rx_snp_bits_mpam_partID",
            "mpam_mpamNS": "io_out_rx_snp_bits_mpam_mpamNS",
        },
    ),
    "rx_snp_out": ("out", {"ready": "io_out_rx_snp_ready"}),
    "cdp_triggers_out": (
        "out",
        {
            "valid": "io_cdp_triggers_valid",
            "data": "io_cdp_triggers_bits_data",
            "pfDepth": "io_cdp_triggers_bits_pfDepth",
            "pfSource": "io_cdp_triggers_bits_pfSource",
            "isHit": "io_cdp_triggers_bits_isHit",
        },
    ),
    "mbist_in": (
        "in",
        {
            "array": "boreChildrenBd_bore_array",
            "all": "boreChildrenBd_bore_all",
            "req": "boreChildrenBd_bore_req",
            "writeen": "boreChildrenBd_bore_writeen",
            "be": "boreChildrenBd_bore_be",
            "addr": "boreChildrenBd_bore_addr",
            "indata": "boreChildrenBd_bore_indata",
            "readen": "boreChildrenBd_bore_readen",
            "addr_rd": "boreChildrenBd_bore_addr_rd",
        },
    ),
    "mbist_out": (
        "out",
        {
            "ack": "boreChildrenBd_bore_ack",
            "outdata": "boreChildrenBd_bore_outdata",
        },
    ),
}


def _pcredit_schemas() -> dict[str, tuple[str, dict[str, str]]]:
    schemas: dict[str, tuple[str, dict[str, str]]] = {}
    for slot in range(16):
        schemas[f"pcredit_{slot}_in"] = (
            "in",
            {"grant": f"io_pCrd_{slot}_grant"},
        )
        schemas[f"pcredit_{slot}_out"] = (
            "out",
            {
                "query_valid": f"io_pCrd_{slot}_query_valid",
                "query_pCrdType": f"io_pCrd_{slot}_query_bits_pCrdType",
                "query_srcID": f"io_pCrd_{slot}_query_bits_srcID",
            },
        )
    return schemas


def _sram_control_schema() -> tuple[str, dict[str, str]]:
    leaves = (
        "ram_hold",
        "ram_bypass",
        "ram_bp_clken",
        "ram_aux_clk",
        "ram_aux_ckbp",
        "ram_mcp_hold",
        "cgen",
    )
    schema: dict[str, str] = {}
    for index in range(18):
        stem = "sigFromSrams_bore" if index == 0 else f"sigFromSrams_bore_{index}"
        for leaf in leaves:
            schema[f"bore{index}_{leaf}"] = f"{stem}_{leaf}"
    return "in", schema


def _all_schemas() -> dict[str, tuple[str, dict[str, str]]]:
    schemas = dict(_CHANNEL_SCHEMAS)
    schemas.update(_pcredit_schemas())
    schemas["sram_control_in"] = _sram_control_schema()
    return schemas


def _normalized_width(pin: Any) -> int:
    """Return the physical bit count, treating Picker's zero-based width as 1."""
    return max(1, int(getattr(pin, "mWidth", 0)))


_A_PAYLOAD_FIELDS = tuple(
    field
    for field in _CHANNEL_SCHEMAS["a_in"][1]
    if field != "valid"
)
_D_PAYLOAD_FIELDS = tuple(
    field
    for field in _CHANNEL_SCHEMAS["d_out"][1]
    if field != "valid"
)
_DEFAULT_READY_INPUTS = (
    "b_in",
    "d_in",
    "l1hint_in",
    "prefetch_resp_in",
    "tx_req_in",
    "tx_rsp_in",
    "tx_dat_in",
)


class Slice3ADriver(AsyncDriver[Mapping[str, Any], Any]):
    """Drive one legal TileLink A payload and wait for its ready handshake."""

    def __init__(self, env: "Slice3Env") -> None:
        self.env = env
        self.clock = env.dut.clock
        self.valid = env.dut.io_in_a_valid
        self.ready = env.dut.io_in_a_ready
        self.payload = env.payloads["a_in"]
        super().__init__(tuple(env.bundles["a_in"].values()), name="slice3-a")

    def validate_request(self, request: Mapping[str, Any]) -> dict[str, int]:
        # Admission is checked against the contract widths, not the current
        # Picker binding.  A narrower wrapper therefore cannot silently shrink
        # the legal producer range.
        return ARequest.from_mapping(request).to_mapping()

    async def _drive_one(self, request: Mapping[str, Any]) -> Any:
        payload = self.validate_request(request)

        def drive() -> None:
            self.payload.drive(payload)
            self.valid.Set(1)

        try:
            return await drive_ready_valid(
                self.clock,
                self.valid,
                self.ready,
                drive,
                bits=self.payload,
            )
        finally:
            self.valid.Set(0)


class Slice3Env:
    """Bind every exported ``Slice_3`` port exactly once.

    ``Bundle.bind`` is intentionally performed against the live Picker object.
    Missing ports, direction mismatches, and duplicate ownership fail during
    construction instead of being papered over with zero defaults.  Widths are
    recorded rather than enforced here: a width mismatch belongs to an
    independent port-contract check, and a wider compliant DUT must remain
    usable through the same binding path.
    """

    def __init__(
        self,
        dut: Any,
        *,
        ut_check: Any = None,
        coverage: Any = None,
        monitor_capacity: int = 64,
    ) -> None:
        self.dut = dut
        self.ut_check = ut_check
        self.coverage = coverage
        self.bundles: dict[str, Bundle] = {}
        self.inputs: dict[str, Bundle] = {}
        self.outputs: dict[str, Bundle] = {}
        self.payloads: dict[str, Bundle] = {}
        self.port_widths: dict[str, int] = {}
        self._directions: dict[str, str] = {}
        self._owners: dict[str, str] = {}
        self._scoreboards: dict[str, Scoreboard] = {}
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None
        self._execution_cm: Any = None
        self.transactions = TransactionLedger()
        self.reference_model = Slice3ReferenceModel()
        self.model = self.reference_model

        # The clock is owned by XCommClockBackend; only reset is written by env.
        self.clock_bundle = self._bind(
            "clock",
            "in",
            {"clock": "clock"},
            immediate=False,
        )
        self.reset_bundle = self._bind(
            "reset",
            "in",
            {"reset": "reset"},
            immediate=True,
        )
        self.control = {
            "clock": self.clock_bundle,
            "reset": self.reset_bundle,
        }

        schemas = _all_schemas()
        self._schemas = schemas
        for name, (direction, schema) in schemas.items():
            bundle = self._bind(name, direction, schema, immediate=True)
            if direction == "in":
                self.inputs[name] = bundle
            else:
                self.outputs[name] = bundle

        self._verify_complete_port_inventory()

        # Picker input pins are not guaranteed to start at zero.  Establish a
        # deterministic idle state for every non-clock input before any scenario
        # drives its own valid transaction or readiness profile.
        self.reset_bundle.drive({"reset": 0})
        for name, (direction, schema) in schemas.items():
            if direction != "in":
                continue
            self.inputs[name].drive({field: 0 for field in schema})

        # Tests manipulate readiness through env methods, never through raw
        # pins.  Start sink-side channels open so a single basic transaction
        # can reach its response without an implicit extra setup step.
        for channel in _DEFAULT_READY_INPUTS:
            self.inputs[channel].drive({"ready": 1})

        for name in ("a_in", "d_out"):
            schema = {
                field: port
                for field, port in schemas[name][1].items()
                if field != "valid"
            }
            self.payloads[name] = Bundle.bind(
                self.dut,
                schema,
                path=f"slice3.{name}.payload",
            )

        self.driver = Slice3ADriver(self)
        self.a_driver = self.driver
        self.d_interface = ReadyValid(
            self.dut.clock,
            self.dut.io_in_d_valid,
            self.dut.io_in_d_ready,
            self.payloads["d_out"],
            role=Role.MONITOR,
            name="slice3.d",
        )
        self.monitor = ReadyValidMonitor(
            self.d_interface,
            decoder=self._decode_d_snapshot,
            delivery="lossless",
            capacity=monitor_capacity,
        )
        self.d_monitor = self.monitor
        self.cycle_monitor = SamplingMonitor(
            RisingEdge(self.dut.clock),
            capture=self._capture_cycle,
            delivery="latest",
            capacity=1,
        )
        self.monitors = (self.monitor, self.cycle_monitor)
        self._prefetch_blocked_by_a = False
        self._pending_prefetch_infos: list[dict[str, int | str]] = []
        self._pending_sinkc_hint_sources: set[int] = set()

    async def open(self) -> "Slice3Env":
        """Start the one clock backend, driver, and monitors for this fixture."""
        if self.execution is not None:
            raise RuntimeError("Slice3Env is already open")
        xclock = self.dut.GetXClock()
        if not xclock.HasClockPin(self.dut.clock):
            xclock.AddPin(self.dut.clock)
        self.backend = XCommClockBackend(xclock)
        self._execution_cm = Execution(
            self.backend,
            agents=[Agent("slice3", driver=self.driver, monitors={f"port{i}": m for i, m in enumerate(self.monitors)})],
        )
        try:
            self.execution = await self._execution_cm.__aenter__()
        except BaseException:
            self._execution_cm = None
            self.execution = None
            self.backend.close()
            self.backend = None
            raise
        return self

    async def close(self) -> None:
        """Close components before the backend and let native_dut Finish later."""
        try:
            if self._execution_cm is not None:
                await self._execution_cm.__aexit__(None, None, None)
        finally:
            self._execution_cm = None
            self.execution = None
            self.reference_model.close()
            if self.backend is not None:
                self.backend.close()
                self.backend = None

    def _decode_d_snapshot(self, snapshot: Any) -> DResponse:
        return DResponse.from_snapshot(snapshot)

    def _capture_cycle(self, event: Any) -> dict[str, Any]:
        captured = {
            name: bundle.sample()
            for name, bundle in self.outputs.items()
        }
        self._sample_cycle_coverage(captured)
        return captured

    @staticmethod
    def _snapshot_ints(snapshot: Mapping[str, Any]) -> dict[str, int]:
        return {name: int(value.as_int()) for name, value in snapshot.items()}

    def _sample_cycle_coverage(self, outputs: Mapping[str, Any]) -> None:
        """Sample raw rising-edge states without manufacturing semantic hits."""
        if self.coverage is None:
            return

        def out(name: str) -> dict[str, int]:
            return self._snapshot_ints(outputs[name])

        def inp(name: str) -> dict[str, int]:
            return self._snapshot_ints(self.inputs[name].sample())

        a = inp("a_in")
        a_ready = out("a_out")["ready"]
        b = out("b_out")
        b_ready = inp("b_in")["ready"]
        c = inp("c_in")
        c_ready = out("c_out")["ready"]
        d = out("d_out")
        d_ready = inp("d_in")["ready"]

        l1_sample: dict[str, Any] = {
            "d_valid": d["valid"],
            "d_ready": d_ready,
            "b_valid": b["valid"],
            "b_ready": b_ready,
        }
        if a["valid"]:
            l1_sample["a_accept"] = int(bool(a_ready))
        if c["valid"]:
            c_accepted = bool(c_ready)
            l1_sample["c_accept"] = int(c_accepted)
            if c_accepted:
                self._pending_sinkc_hint_sources.add(c["source"])
            if c_accepted and c["opcode"] == 5:
                l1_sample["c_operation"] = "release_data"
            elif c_accepted and c["opcode"] == 6:
                l1_sample["c_operation"] = "invalidate"
        self.coverage.sample_l1tl(l1_sample)

        txn_req_ready = inp("tx_req_in")["ready"]
        txn_rsp = out("tx_rsp_out")
        txn_rsp_ready = inp("tx_rsp_in")["ready"]
        txn_dat = out("tx_dat_out")
        txn_dat_ready = inp("tx_dat_in")["ready"]
        chi_tx_sample: dict[str, Any] = {
            "tx_req_ready": txn_req_ready,
            "tx_rsp_valid": txn_rsp["valid"],
            "tx_rsp_ready": txn_rsp_ready,
            "tx_dat_valid": txn_dat["valid"],
            "tx_dat_ready": txn_dat_ready,
        }
        if txn_dat["valid"]:
            chi_tx_sample["tx_dat_beat"] = txn_dat["dataID"]
        self.coverage.sample_chi_tx(chi_tx_sample)

        rx_dat = inp("rx_dat_in")
        if rx_dat["valid"]:
            self.coverage.sample_chi_rx({"rxdat_dataid": rx_dat["dataID"]})

        prefetch_req = inp("prefetch_req_in")
        prefetch_ready = out("prefetch_req_out")["ready"]
        if prefetch_req["valid"] and a["valid"] and not prefetch_ready:
            self._prefetch_blocked_by_a = True
            self.coverage.sample_prefetch_hint(
                {
                    "prefetch_arbitration": "a_valid_blocked",
                    "prefetch_l2pft": int(
                        prefetch_req["pfSource"] in {8, 9}
                    ),
                    "prefetch_set_low": prefetch_req["set"] & 0x3,
                }
            )
        elif prefetch_req["valid"] and prefetch_ready:
            arbitration = (
                "accepted_after_a"
                if self._prefetch_blocked_by_a
                else "a_idle_accept"
            )
            self._prefetch_blocked_by_a = False
            prefetch_info: dict[str, int | str] = {
                "arbitration": arbitration,
                "l2pft": int(prefetch_req["pfSource"] in {8, 9}),
                "set_low": prefetch_req["set"] & 0x3,
            }
            self._pending_prefetch_infos.append(prefetch_info)
            self.coverage.sample_prefetch_hint(
                {
                    "prefetch_arbitration": arbitration,
                    "prefetch_l2pft": prefetch_info["l2pft"],
                    "prefetch_set_low": prefetch_info["set_low"],
                }
            )

        train = out("prefetch_train_out")
        if train["valid"]:
            self.coverage.sample_prefetch_hint(
                {
                    "train_event": "hit" if train["hit"] else "miss",
                    "train_cdp_event": "train",
                }
            )
        cdp = out("cdp_triggers_out")
        if cdp["valid"]:
            self.coverage.sample_prefetch_hint({"train_cdp_event": "cdp"})

        hint = out("l1hint_out")
        hint_ready = inp("l1hint_in")["ready"]
        if hint["valid"]:
            hint_sample: dict[str, Any] = {"hint_ready": hint_ready}
            if hint_ready:
                source_id = hint["sourceId"]
                if source_id in self._pending_sinkc_hint_sources:
                    hint_sample["hint_source"] = "sinkc"
                    self._pending_sinkc_hint_sources.discard(source_id)
                if source_id <= 0x23:
                    source_class = source_id
                elif source_id == 0x24:
                    source_class = 0x24
                elif source_id <= 0x3F:
                    source_class = source_id
                elif source_id in {0x40, 0xC0}:
                    source_class = source_id
                else:
                    source_class = -1
                hint_sample.update(
                    {
                        "hint_source_id_class": source_class,
                        "hint_has_data": hint["hasData"],
                    }
                )
            self.coverage.sample_prefetch_hint(hint_sample)

        reset = self._snapshot_ints(self.reset_bundle.sample())["reset"]
        if reset:
            self.coverage.sample_mbist_reset(
                {"reset_window": "during_reset"}
            )

    def sample_checked_d_response(self, response: DResponse) -> None:
        """Mark a D outcome only after the response has been identity-bound."""
        if self.coverage is not None:
            self.coverage.sample_l1tl({"a_outcome": "d_response"})

    def sample_checked_txreq(
        self,
        tx_req: Mapping[str, int],
        *,
        ready: int,
        origin: str | None = None,
        queue_state: str | None = None,
        a_slice_bits: int | None = None,
        mshr_occupancy: int | None = None,
    ) -> None:
        """Sample one checked TXREQ snapshot against the independent ledger."""
        if self.coverage is None:
            return
        if origin is None:
            origin = (
                "pipe"
                if tx_req["qos"] == 0xE
                and tx_req["order"] == 0
                and tx_req["snpAttr"] == 1
                else "mshr"
            )
        txn_id = tx_req["txnID"]
        chi_sample: dict[str, Any] = {
            "tx_req_ready": int(bool(ready)),
            "tx_req_origin": origin,
            "tx_req_slot": txn_id & 0xF,
        }
        if queue_state is not None:
            chi_sample["tx_req_queue_state"] = queue_state
        self.coverage.sample_chi_tx(chi_sample)

        matched = next(
            (
                handle
                for handle in self.transactions.records
                if handle.state is TransactionState.ACCEPTED
                and ((handle.request.address & ~0xC0) == (tx_req["addr"] & ~0xC0))
            ),
            None,
        )
        if a_slice_bits is None and matched is not None:
            a_slice_bits = (matched.request.address >> 6) & 0x3
        if a_slice_bits is not None and matched is not None:
            self.coverage.sample_l1tl(
                {
                    "a_slice_bits": a_slice_bits,
                    "a_outcome": "txreq_miss",
                }
            )
        if matched is not None and (txn_id & 0xFF) < 16:
            if mshr_occupancy is None:
                mshr_occupancy = sum(
                    handle.state is TransactionState.ACCEPTED
                    for handle in self.transactions.records
                )
            self.coverage.sample_miss(
                {
                    "mshr_slot": txn_id & 0xF,
                    "mshr_occupancy": mshr_occupancy,
                }
            )

    def _bind(
        self,
        name: str,
        direction: str,
        schema: Mapping[str, str],
        *,
        immediate: bool,
    ) -> Bundle:
        if direction not in {"in", "out"}:
            raise ValueError(f"unsupported direction for {name}: {direction!r}")
        if not schema:
            raise ValueError(f"empty port schema for {name}")
        for field, port_name in schema.items():
            if not hasattr(self.dut, port_name):
                raise AttributeError(
                    f"{name}.{field}: missing physical Slice_3 port {port_name!r}"
                )
            pin = getattr(self.dut, port_name)
            expected = pin.In if direction == "in" else pin.Out
            actual = getattr(pin, "mIOType", None)
            if actual != expected:
                raise ValueError(
                    f"{name}.{field}: port {port_name!r} has direction {actual!r}, "
                    f"expected {direction}"
                )
            if port_name in self._owners:
                raise ValueError(
                    f"physical port {port_name!r} is claimed by both "
                    f"{self._owners[port_name]!r} and {name!r}"
                )
            self._owners[port_name] = name
            self._directions[port_name] = direction
            self.port_widths[port_name] = _normalized_width(pin)

        bundle = Bundle.bind(self.dut, dict(schema), path=f"slice3.{name}")
        if direction == "in" and immediate:
            for pin in bundle.values():
                pin.AsImmWrite()
        self.bundles[name] = bundle
        return bundle

    def _verify_complete_port_inventory(self) -> None:
        physical = {
            name
            for name, value in vars(self.dut).items()
            if hasattr(value, "mIOType") and hasattr(value, "mWidth")
        }
        missing = sorted(physical - set(self._owners))
        if missing:
            raise RuntimeError(
                "Slice3Env did not bind every exported DUT port: "
                + ", ".join(missing)
            )
        unknown = sorted(set(self._owners) - physical)
        if unknown:
            raise RuntimeError(
                "Slice3Env bound ports that are not exported by this DUT: "
                + ", ".join(unknown)
            )

    def sample_outputs(self, name: str) -> Any:
        """Capture one immutable snapshot from a named output bundle."""
        try:
            return self.outputs[name].sample()
        except KeyError as exc:
            raise KeyError(f"unknown Slice_3 output bundle: {name!r}") from exc

    def drive_inputs(self, name: str, values: Mapping[str, Any]) -> None:
        """Drive a named input bundle using only its declared fields."""
        try:
            bundle = self.inputs[name]
        except KeyError as exc:
            raise KeyError(f"unknown Slice_3 input bundle: {name!r}") from exc
        bundle.drive(dict(values))

    async def reset(
        self,
        *,
        assert_cycles: int = 2,
        release_cycles: int = 1,
        post_reset_cycles: int = 1024,
    ) -> None:
        """Apply reset and wait for the inferred post-reset startup sweep.

        RequestArb keeps ``resetFinish`` low while a 10-bit counter walks from
        0x3ff to zero, so a request may enter RequestBuffer immediately after
        reset but cannot reach the directory pipeline until 1024 rising edges
        have elapsed.  Callers that intentionally probe the reset window can
        pass ``post_reset_cycles=0``.
        """
        if self.execution is None:
            raise RuntimeError("Slice3Env.reset() requires an open environment")
        if assert_cycles < 1 or release_cycles < 1:
            raise ValueError("reset cycle counts must be positive")
        if type(post_reset_cycles) is not int or post_reset_cycles < 0:
            raise ValueError("post_reset_cycles must be a non-negative int")
        self.reset_bundle.drive({"reset": 1})
        try:
            await ClockCycles(self.dut.clock, assert_cycles)
        finally:
            self.reset_bundle.drive({"reset": 0})
        await ClockCycles(
            self.dut.clock,
            max(release_cycles, post_reset_cycles),
        )

    def set_ready(self, channel: str, ready: int | bool) -> None:
        """Set a declared sink-ready input without exposing a physical pin."""
        if type(ready) is bool:
            normalized = int(ready)
        elif type(ready) is int and ready in (0, 1):
            normalized = ready
        else:
            raise ValueError("ready must be 0, 1, or a bool")
        try:
            direction, schema = self._schemas[channel]
        except KeyError as exc:
            raise KeyError(f"unknown Slice_3 channel: {channel!r}") from exc
        if direction != "in" or "ready" not in schema:
            raise ValueError(f"Slice_3 channel {channel!r} has no input ready")
        self.inputs[channel].drive({"ready": normalized})

    def sample_d_response(self) -> DResponse:
        """Decode the current D output together with its sampled widths."""
        return DResponse.from_snapshot(self.sample_outputs("d_out"))

    def offer_a(self, request: Mapping[str, Any]) -> ARequestHandle:
        """Validate and offer one A request, returning its lifecycle handle.

        Calling this method submits the native driver work immediately.  The
        returned handle is in ``OFFERED`` until :meth:`accept_a` observes the
        actual ``valid && ready`` handshake.
        """
        if self.execution is None:
            raise RuntimeError("Slice3Env.offer_a() requires an open environment")
        parsed = ARequest.from_mapping(request)
        self.transactions.validate_new_source(parsed.source)
        acceptance = self.driver.send(parsed.to_mapping())
        return self.transactions.offer(parsed, acceptance)

    async def accept_a(
        self,
        request: ARequestHandle,
        *,
        timeout_seconds: float | None = 5.0,
    ) -> ARequestHandle:
        """Wait for the offered request to be accepted by the real DUT."""
        if self.execution is None:
            raise RuntimeError("Slice3Env.accept_a() requires an open environment")
        if not any(record is request for record in self.transactions.records):
            raise TransactionValidationError(
                "A request handle does not belong to this environment"
            )
        if request.state.value != "offered":
            raise InvalidTransactionStateError(
                f"transaction {request.uid} cannot be accepted from "
                f"{request.state.value}"
            )

        if timeout_seconds is None:
            event = await request._acceptance
        else:
            async with asyncio.timeout(timeout_seconds):
                event = await request._acceptance
        request._mark_accepted(event)
        return request

    def cancel_offer_a(self, request: ARequestHandle, *, reason: str) -> None:
        """Withdraw a driver submission only while it has not been accepted."""
        if not any(record is request for record in self.transactions.records):
            raise TransactionValidationError(
                "A request handle does not belong to this environment"
            )
        if request.state.value != "offered":
            raise InvalidTransactionStateError(
                f"transaction {request.uid} cannot be cancelled from "
                f"{request.state.value}"
            )
        cancel = getattr(request._acceptance, "cancel", None)
        if not callable(cancel):
            raise RuntimeError(
                "the native driver submission cannot be cancelled before acceptance"
            )
        cancelled = cancel()
        if cancelled is False:
            raise InvalidTransactionStateError(
                f"transaction {request.uid} was no longer cancellable"
            )
        request._mark_cancelled(reason)

    async def send_a(
        self,
        request: Mapping[str, Any],
        *,
        timeout_seconds: float | None = 5.0,
    ) -> ARequestHandle:
        """Offer and accept one A request; acceptance does not imply response."""
        handle = self.offer_a(request)
        return await self.accept_a(handle, timeout_seconds=timeout_seconds)

    @staticmethod
    def _response_from_transfer(transfer: Any) -> DResponse:
        value = transfer.value
        if not isinstance(value, DResponse):
            raise TypeError("D monitor decoder did not produce a Slice3 DResponse")
        tick = getattr(transfer.event, "tick", None)
        return DResponse(fields=value.fields, widths=value.widths, tick=tick)

    def bind_d_response(self, response: DResponse) -> ARequestHandle | None:
        """Bind one observed D response to the unique outstanding source, if any."""
        if not isinstance(response, DResponse):
            raise TypeError("response must be a DResponse")
        source = response.fields["source"]
        matches = [
            record
            for record in self.transactions.records
            if record.state is TransactionState.ACCEPTED
            and record.request.source == source
        ]
        if len(matches) != 1:
            self.transactions.record_unmatched(response)
            return None
        matches[0]._mark_responded(response)
        self.sample_checked_d_response(response)
        return matches[0]

    async def recv_d_any(
        self,
        *,
        timeout_seconds: float | None = 5.0,
    ) -> tuple[ARequestHandle, DResponse]:
        """Return the next D handshake and bind it by accepted-source identity.

        Concurrent requests may complete out of order.  Reading one response
        from the sole D monitor and selecting the outstanding request by its
        returned source keeps that response flow single-consumer while avoiding
        an ordering assumption.  An unknown or duplicate source is retained as
        unmatched evidence and rejected.
        """
        if self.execution is None:
            raise RuntimeError("Slice3Env.recv_d_any() requires an open environment")
        if timeout_seconds is None:
            transfer = await self.monitor.recv()
        else:
            async with asyncio.timeout(timeout_seconds):
                transfer = await self.monitor.recv()

        response = self._response_from_transfer(transfer)
        request = self.bind_d_response(response)
        if request is None:
            source = response.fields["source"]
            raise TransactionValidationError(
                f"D response source {source:#x} matched 0 outstanding A requests"
            )
        return request, response

    async def recv_d(
        self,
        request: ARequestHandle | None = None,
        *,
        timeout_seconds: float | None = 5.0,
    ) -> DResponse:
        """Return one immutable D handshake and optionally bind it by source."""
        if self.execution is None:
            raise RuntimeError("Slice3Env.recv_d() requires an open environment")
        if timeout_seconds is None:
            transfer = await self.monitor.recv()
        else:
            async with asyncio.timeout(timeout_seconds):
                transfer = await self.monitor.recv()

        value = transfer.value
        if not isinstance(value, DResponse):
            raise TypeError(
                "D monitor decoder did not produce a Slice3 DResponse"
            )
        tick = getattr(transfer.event, "tick", None)
        response = DResponse(
            fields=value.fields,
            widths=value.widths,
            tick=tick,
        )

        if request is None:
            self.transactions.record_unmatched(response)
            return response

        if not any(record is request for record in self.transactions.records):
            raise TransactionValidationError(
                "A request handle does not belong to this environment"
            )
        request._mark_responded(response)
        self.sample_checked_d_response(response)
        return response

    def finish_a(
        self,
        request: ARequestHandle,
        *,
        expected: DExpectation,
        checkpoint: str,
    ) -> DResponse:
        """Compare an independent expectation and settle one responded request."""
        if not any(record is request for record in self.transactions.records):
            raise TransactionValidationError(
                "A request handle does not belong to this environment"
            )
        if not isinstance(expected, DExpectation):
            raise TypeError("expected must be a DExpectation")
        if not isinstance(checkpoint, str) or not checkpoint:
            raise ValueError("checkpoint must be a non-empty matrix id")
        if request.state.value != "responded" or request.response is None:
            raise InvalidTransactionStateError(
                f"transaction {request.uid} cannot be checked in "
                f"{request.state.value}"
            )

        self.check(
            checkpoint,
            expected=expected.comparable(),
            actual=request.response.comparable(),
        )
        request._mark_completed()
        return request.response

    def settle_a(self, request: ARequestHandle) -> DResponse:
        """Settle a response already compared through a composite observation."""
        if not any(record is request for record in self.transactions.records):
            raise TransactionValidationError(
                "A request handle does not belong to this environment"
            )
        if request.state.value != "responded" or request.response is None:
            raise InvalidTransactionStateError(
                f"transaction {request.uid} cannot be settled in "
                f"{request.state.value}"
            )
        request._mark_completed()
        return request.response

    def finish(self) -> dict[str, int]:
        """Reject unsettled or unmatched work and return lifecycle counts."""
        try:
            return self.transactions.finish()
        except OutstandingTransactionsError:
            raise

    def transaction_counts(self) -> dict[str, int]:
        """Return offered/accepted/responded/completed/outstanding accounting."""
        return self.transactions.counts()

    async def latest_cycle(
        self,
        *,
        timeout_seconds: float | None = 5.0,
    ) -> Any:
        """Return a same-edge all-output snapshot captured by the cycle monitor."""
        if self.execution is None:
            raise RuntimeError(
                "Slice3Env.latest_cycle() requires an open environment"
            )
        if timeout_seconds is None:
            return await self.cycle_monitor.recv()
        async with asyncio.timeout(timeout_seconds):
            return await self.cycle_monitor.recv()

    async def step_cycles(self, count: int = 1) -> None:
        """Advance the owned Execution by a bounded number of clock cycles."""
        if self.execution is None:
            raise RuntimeError("Slice3Env.step_cycles() requires an open environment")
        if type(count) is not int or count < 1:
            raise ValueError("cycle count must be a positive int")
        await ClockCycles(self.dut.clock, count)

    async def wait_for_output(
        self,
        output_name: str,
        *,
        field: str = "valid",
        expected: int = 1,
        timeout_cycles: int = 64,
    ) -> Any:
        """Wait up to a bounded number of cycles for one named output value."""
        if type(expected) is not int:
            raise ValueError("expected output value must be an int")
        if type(timeout_cycles) is not int or timeout_cycles < 1:
            raise ValueError("timeout_cycles must be a positive int")
        for _ in range(timeout_cycles):
            await self.step_cycles()
            snapshot = self.sample_outputs(output_name)
            if snapshot[field].as_int() == expected:
                return snapshot
        raise TimeoutError(
            f"{output_name}.{field} did not reach {expected} "
            f"within {timeout_cycles} cycles"
        )

    async def pulse_input(
        self,
        input_name: str,
        values: Mapping[str, Any],
        *,
        hold_cycles: int = 1,
    ) -> None:
        """Drive one valid input transaction for a bounded clock window."""
        if "valid" not in values:
            raise ValueError("pulse_input requires a complete transaction with valid")
        if type(hold_cycles) is not int or hold_cycles < 1:
            raise ValueError("hold_cycles must be a positive int")
        self.drive_inputs(input_name, values)
        try:
            await self.step_cycles(hold_cycles)
        finally:
            idle = dict(values)
            idle["valid"] = 0
            self.drive_inputs(input_name, idle)

    def sample_all(self) -> dict[str, Any]:
        """Synchronously sample every output bundle at the current stable point."""
        return {
            name: bundle.sample()
            for name, bundle in self.outputs.items()
        }

    def check(
        self,
        checkpoint: str,
        *,
        expected: Any,
        actual: Any,
        context: Any = None,
    ) -> None:
        """Compare complete values through the native matrix checker when present."""
        if self.ut_check is not None:
            self.ut_check(checkpoint, expected=expected, actual=actual)
            return
        scoreboard = self._scoreboards.get(checkpoint)
        if scoreboard is None:
            scoreboard = Scoreboard(checkpoint)
            self._scoreboards[checkpoint] = scoreboard
        scoreboard.check(expected=expected, actual=actual, context=context)

    def check_widths(
        self,
        output_name: str,
        expected_widths: Mapping[str, int],
        *,
        checkpoint: str = "M-ENV-PORT-WIDTH",
    ) -> None:
        """Check only the currently readable output widths against the contract."""
        snapshot = self.sample_outputs(output_name)
        fields = tuple(expected_widths)
        actual = tuple(snapshot[field].width for field in fields)
        expected = tuple(expected_widths[field] for field in fields)
        self.check(checkpoint, expected=expected, actual=actual)


__all__ = [
    "ARequest",
    "ARequestHandle",
    "DExpectation",
    "DResponse",
    "DuplicateSourceError",
    "InvalidTransactionStateError",
    "OutstandingTransactionsError",
    "Slice3ADriver",
    "Slice3Env",
    "Slice3ReferenceModel",
    "TransactionLedger",
    "TransactionState",
    "TransactionValidationError",
    "minimal_legal_get",
]
