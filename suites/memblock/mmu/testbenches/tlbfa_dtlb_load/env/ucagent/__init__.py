"""TLBFA_1 Toffee environment: port bundles, unique cycle driver and sampling.

Port widths and field presence follow the design specification
``ut_project/docs/spec/design/TLBFA_1.md`` and are verified against the actual
Picker package at bind time.  Read lane 3 omits the stage-2 response fields
(OBS-RESP3) unless a future compliant package exports all of them; partial
presence is reported as a binding error instead of being silently skipped.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from toffee import (
    Bundle,
    Field,
    XCommClockBackend,
    Execution,
    RisingEdge,
    FallingEdge,
)

from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent.transactions import (
    CSR_FIELD_WIDTHS,
    AcceptanceBatch,
    CycleObservation,
    LANE_COUNT,
    ReadRequest,
    ReadTransaction,
    SampledResponse,
    SfenceRequest,
    SfenceTransaction,
    WriteRequest,
    WriteTransaction,
    validate_csr_fields,
)

from .checker import (
    LANE3_STAGE2_ABSENT,
    compare_response,
    expected_read_fields,
    expected_response_widths,
    uncompared_response_fields,
)

WAY_COUNT = 48

_PERM_STAGE0 = ("pf", "af", "v", "d", "a", "u", "x", "w", "r")
_PERM_STAGE1 = ("pf", "af", "v", "d", "a", "u", "x", "w", "r")
_GPERM_STAGE0 = ("pf", "af", "d", "a", "x", "w", "r")
_GPERM_STAGE1 = ("pf", "af", "d", "a", "x", "w", "r")

_SFENCE_FIELDS = ("valid", "rs1", "rs2", "addr", "id", "hv", "hg")
_CSR_FIELDS = tuple(CSR_FIELD_WIDTHS)


def _read_req_schema(lane: int) -> dict[str, Field]:
    prefix = f"io_r_req_{lane}_"
    return {
        "valid": Field(f"{prefix}valid", width=1),
        "vpn": Field(f"{prefix}bits_vpn", width=38),
        "s2xlate": Field(f"{prefix}bits_s2xlate", width=2),
        "from_hw_prefetch": Field(f"{prefix}bits_fromHwPrefetch", width=1),
    }


def _stage2_entries(lane: int) -> list[tuple[str, str, int]]:
    prefix = f"io_r_resp_{lane}_bits_"
    entries: list[tuple[str, str, int]] = [
        ("ppn_1", f"{prefix}ppn_1", 36),
        ("pbmt_1", f"{prefix}pbmt_1", 2),
        ("g_pbmt_1", f"{prefix}g_pbmt_1", 2),
    ]
    entries.extend(
        (f"perm_1_{bit}", f"{prefix}perm_1_{bit}", 1) for bit in _PERM_STAGE1
    )
    entries.extend(
        (f"g_perm_1_{bit}", f"{prefix}g_perm_1_{bit}", 1) for bit in _GPERM_STAGE1
    )
    entries.append(("s2xlate_0", f"{prefix}s2xlate_0", 2))
    return entries


def _read_resp_schema(lane: int, *, include_stage2: bool) -> dict[str, Field]:
    prefix = f"io_r_resp_{lane}_bits_"
    schema: dict[str, Field] = {
        "hit": Field(f"{prefix}hit", width=1),
        "ppn_0": Field(f"{prefix}ppn_0", width=36),
        "pbmt_0": Field(f"{prefix}pbmt_0", width=2),
        "g_pbmt_0": Field(f"{prefix}g_pbmt_0", width=2),
    }
    for bit in _PERM_STAGE0:
        schema[f"perm_0_{bit}"] = Field(f"{prefix}perm_0_{bit}", width=1)
    for bit in _GPERM_STAGE0:
        schema[f"g_perm_0_{bit}"] = Field(f"{prefix}g_perm_0_{bit}", width=1)
    if include_stage2:
        for key, port, width in _stage2_entries(lane):
            schema[key] = Field(port, width=width)
    return schema


def _write_schema() -> dict[str, Field]:
    prefix = "io_w_bits_"
    schema: dict[str, Field] = {
        "valid": Field("io_w_valid", width=1),
        "way_idx": Field(f"{prefix}wayIdx", width=6),
        "data_s2xlate": Field(f"{prefix}data_s2xlate", width=2),
        "s1_entry_tag": Field(f"{prefix}data_s1_entry_tag", width=35),
        "s1_entry_asid": Field(f"{prefix}data_s1_entry_asid", width=16),
        "s1_entry_vmid": Field(f"{prefix}data_s1_entry_vmid", width=14),
        "s1_entry_n": Field(f"{prefix}data_s1_entry_n", width=1),
        "s1_entry_pbmt": Field(f"{prefix}data_s1_entry_pbmt", width=2),
        "s1_entry_perm_d": Field(f"{prefix}data_s1_entry_perm_d", width=1),
        "s1_entry_perm_a": Field(f"{prefix}data_s1_entry_perm_a", width=1),
        "s1_entry_perm_g": Field(f"{prefix}data_s1_entry_perm_g", width=1),
        "s1_entry_perm_u": Field(f"{prefix}data_s1_entry_perm_u", width=1),
        "s1_entry_perm_x": Field(f"{prefix}data_s1_entry_perm_x", width=1),
        "s1_entry_perm_w": Field(f"{prefix}data_s1_entry_perm_w", width=1),
        "s1_entry_perm_r": Field(f"{prefix}data_s1_entry_perm_r", width=1),
        "s1_entry_level": Field(f"{prefix}data_s1_entry_level", width=2),
        "s1_entry_v": Field(f"{prefix}data_s1_entry_v", width=1),
        "s1_entry_ppn": Field(f"{prefix}data_s1_entry_ppn", width=41),
        "s1_pf": Field(f"{prefix}data_s1_pf", width=1),
        "s1_af": Field(f"{prefix}data_s1_af", width=1),
        "s2_entry_tag": Field(f"{prefix}data_s2_entry_tag", width=38),
        "s2_entry_vmid": Field(f"{prefix}data_s2_entry_vmid", width=14),
        "s2_entry_n": Field(f"{prefix}data_s2_entry_n", width=1),
        "s2_entry_pbmt": Field(f"{prefix}data_s2_entry_pbmt", width=2),
        "s2_entry_ppn": Field(f"{prefix}data_s2_entry_ppn", width=38),
        "s2_entry_perm_d": Field(f"{prefix}data_s2_entry_perm_d", width=1),
        "s2_entry_perm_a": Field(f"{prefix}data_s2_entry_perm_a", width=1),
        "s2_entry_perm_x": Field(f"{prefix}data_s2_entry_perm_x", width=1),
        "s2_entry_perm_w": Field(f"{prefix}data_s2_entry_perm_w", width=1),
        "s2_entry_perm_r": Field(f"{prefix}data_s2_entry_perm_r", width=1),
        "s2_entry_level": Field(f"{prefix}data_s2_entry_level", width=2),
        "s2_gpf": Field(f"{prefix}data_s2_gpf", width=1),
        "s2_gaf": Field(f"{prefix}data_s2_gaf", width=1),
        "from_hw_prefetch": Field(f"{prefix}data_fromHwPrefetch", width=1),
    }
    for index in range(8):
        schema[f"s1_ppn_low_{index}"] = Field(
            f"{prefix}data_s1_ppn_low_{index}", width=3
        )
        schema[f"s1_valididx_{index}"] = Field(
            f"{prefix}data_s1_valididx_{index}", width=1
        )
        schema[f"s1_pteidx_{index}"] = Field(
            f"{prefix}data_s1_pteidx_{index}", width=1
        )
    return schema


def _sfence_schema() -> dict[str, Field]:
    return {
        "valid": Field("io_sfence_valid", width=1),
        "rs1": Field("io_sfence_bits_rs1", width=1),
        "rs2": Field("io_sfence_bits_rs2", width=1),
        "addr": Field("io_sfence_bits_addr", width=50),
        "id": Field("io_sfence_bits_id", width=16),
        "hv": Field("io_sfence_bits_hv", width=1),
        "hg": Field("io_sfence_bits_hg", width=1),
    }


def _csr_schema() -> dict[str, Field]:
    return {
        "satp_asid": Field("io_csr_satp_asid", width=16),
        "vsatp_asid": Field("io_csr_vsatp_asid", width=16),
        "hgatp_vmid": Field("io_csr_hgatp_vmid", width=16),
        "mbmc_BME": Field("io_csr_mbmc_BME", width=1),
        "mbmc_CMODE": Field("io_csr_mbmc_CMODE", width=1),
        "priv_fenceVirt": Field("io_csr_priv_fenceVirt", width=1),
        "pfRefresh_enable": Field("io_csr_pfRefresh_enable", width=1),
        "pf_clear": Field("io_pfClear", width=1),
    }


def _touch_schema(lane: int) -> dict[str, Field]:
    return {
        "valid": Field(f"io_access_{lane}_touch_ways_valid", width=1),
        "bits": Field(f"io_access_{lane}_touch_ways_bits", width=6),
    }


class TLBFA1Ports:
    """Bundle bindings for every TLBFA_1 input and output channel."""

    def __init__(self, dut: Any):
        self.dut = dut
        self.clock = dut.clock
        self.reset = Bundle.bind(dut, {"reset": Field("reset", width=1)})
        self.read_req = [
            Bundle.bind(dut, _read_req_schema(lane)) for lane in range(LANE_COUNT)
        ]
        self.read_resp: list[Bundle] = []
        self.read_resp_fields: list[tuple[str, ...]] = []
        self.read_resp_stage2: list[bool] = []
        for lane in range(LANE_COUNT):
            if lane == 3:
                stage2 = _stage2_entries(lane)
                present = [hasattr(dut, port) for _, port, _ in stage2]
                if any(present) and not all(present):
                    missing = [
                        port
                        for (_, port, _), ok in zip(stage2, present)
                        if not ok
                    ]
                    raise AttributeError(
                        "lane 3 stage-2 response ports partially present; "
                        f"missing {missing}"
                    )
                include_stage2 = all(present)
            else:
                include_stage2 = True
            schema = _read_resp_schema(lane, include_stage2=include_stage2)
            self.read_resp.append(Bundle.bind(dut, schema))
            self.read_resp_fields.append(tuple(schema.keys()))
            self.read_resp_stage2.append(include_stage2)
        self.write = Bundle.bind(dut, _write_schema())
        self.write_fields = tuple(_write_schema().keys())
        self.sfence = Bundle.bind(dut, _sfence_schema())
        self.csr = Bundle.bind(dut, _csr_schema())
        self.multi_hit = Bundle.bind(
            dut, {"multi_hit": Field("io_multiHit", width=1)}
        )
        self.touch = [
            Bundle.bind(dut, _touch_schema(lane)) for lane in range(LANE_COUNT)
        ]
        self.input_bundles = (
            [self.reset] + self.read_req + [self.write, self.sfence, self.csr]
        )
        self.output_bundles = self.read_resp + [self.multi_hit] + self.touch
        for bundle in self.input_bundles:
            for pin in bundle.values():
                pin.AsImmWrite()

    def lane3_unexported_fields(self) -> tuple[str, ...]:
        return LANE3_STAGE2_ABSENT if not self.read_resp_stage2[3] else ()


class TLBFA1Env:
    """Cycle-accurate transactional wrapper around the native TLBFA_1 DUT."""

    def __init__(self, dut: Any, ut_check=None):
        self.dut = dut
        self.ut_check = ut_check
        self.ports = TLBFA1Ports(dut)
        if not getattr(dut, "_tlbfa1_clock_registered", False):
            dut.InitClock("clock")
            dut._tlbfa1_clock_registered = True
        self.backend = XCommClockBackend(dut.GetXClock())
        self._execution: Execution | None = None
        self._csr_state: dict[str, int] = {name: 0 for name in _CSR_FIELDS}
        self._state: dict[str, Any] = {}
        self._cycle_index = 0
        self._outstanding = 0
        self._pending_reads: dict[int, ReadTransaction] = {}
        self._pending_write: WriteTransaction | None = None
        self._pending_sfence: SfenceTransaction | None = None
        self._awaiting_response: dict[int, ReadTransaction] = {}
        self._next_transaction_id = 0
        self._closed = False
        self.prepare_idle()

    def _reset_inputs(self) -> None:
        self._csr_state = {name: 0 for name in _CSR_FIELDS}
        self.prepare_idle()

    def prepare_idle(self) -> None:
        self._state = {
            "reset": {"reset": 0},
            "read_req": [
                {"valid": 0, "vpn": 0, "s2xlate": 0, "from_hw_prefetch": 0}
                for _ in range(LANE_COUNT)
            ],
            "write": {name: 0 for name in self.ports.write_fields},
            "sfence": {name: 0 for name in _SFENCE_FIELDS},
            "csr": dict(self._csr_state),
        }

    async def __aenter__(self) -> "TLBFA1Env":
        if self._execution is None:
            execution = Execution(self.backend)
            await execution.__aenter__()
            self._execution = execution
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, tb)
        finally:
            self._execution = None

    def close(self) -> None:
        if not self._closed:
            self.backend.close()
            self._closed = True

    def drive_inputs(self) -> None:
        """Write the prepared cycle state to the bound DUT pins."""
        self._state["csr"] = dict(self._csr_state)
        self.ports.reset.drive(self._state["reset"])
        for lane in range(LANE_COUNT):
            self.ports.read_req[lane].drive(self._state["read_req"][lane])
        self.ports.write.drive(self._state["write"])
        self.ports.sfence.drive(self._state["sfence"])
        self.ports.csr.drive(self._state["csr"])

    async def cycle(self) -> None:
        """Drive prepared inputs at the falling edge and advance one rising edge."""
        await FallingEdge(self.ports.clock)
        self.drive_inputs()
        await RisingEdge(self.ports.clock)
        self._cycle_index += 1

    def prepare_reset(self, level: int) -> None:
        self._state["reset"]["reset"] = level

    def prepare_read(self, request: ReadRequest) -> None:
        signals = request.signals()
        expected = {"valid", "vpn", "s2xlate", "from_hw_prefetch"}
        unknown = sorted(set(signals) - expected)
        missing = sorted(expected - set(signals))
        if unknown or missing:
            raise KeyError(
                f"read request signal mismatch: missing={missing} unknown={unknown}"
            )
        self._state["read_req"][request.lane] = signals

    def prepare_write(self, write: WriteRequest) -> None:
        signals = write.signals()
        unknown = sorted(set(signals) - set(self.ports.write_fields))
        missing = sorted(
            set(self.ports.write_fields) - set(signals) - {"valid"}
        )
        if unknown or missing:
            raise KeyError(
                f"write request signal mismatch: missing={missing} unknown={unknown}"
            )
        payload = {name: 0 for name in self.ports.write_fields}
        payload.update(signals)
        payload["valid"] = 1
        self._state["write"] = payload

    def prepare_sfence(self, sfence: SfenceRequest) -> None:
        signals = sfence.signals()
        expected = set(_SFENCE_FIELDS)
        unknown = sorted(set(signals) - expected)
        missing = sorted(expected - set(signals))
        if unknown or missing:
            raise KeyError(
                f"sfence request signal mismatch: missing={missing} unknown={unknown}"
            )
        payload = {name: 0 for name in _SFENCE_FIELDS}
        payload.update(signals)
        self._state["sfence"] = payload

    def set_csr(self, **fields: Any) -> None:
        validated = validate_csr_fields(fields)
        self._csr_state.update(validated)
        self._state["csr"] = dict(self._csr_state)

    def sample_lane(self, lane: int) -> dict[str, int]:
        snapshot = self.ports.read_resp[lane].sample()
        return {
            name: snapshot[name].as_int()
            for name in self.ports.read_resp_fields[lane]
        }

    def sample_lane_with_widths(self, lane: int) -> dict[str, tuple[int, int]]:
        snapshot = self.ports.read_resp[lane].sample()
        return {
            name: (snapshot[name].as_int(), snapshot[name].width)
            for name in self.ports.read_resp_fields[lane]
        }

    def sample_all(
        self,
    ) -> tuple[
        dict[int, SampledResponse], int, dict[int, dict[str, int]]
    ]:
        responses: dict[int, SampledResponse] = {}
        for lane in range(LANE_COUNT):
            samples = self.sample_lane_with_widths(lane)
            responses[lane] = SampledResponse.from_samples(
                lane=lane, cycle=self._cycle_index, samples=samples
            )
        multi_hit = self.ports.multi_hit.sample()["multi_hit"].as_int()
        touch = {}
        for lane in range(LANE_COUNT):
            snap = self.ports.touch[lane].sample()
            touch[lane] = {
                "valid": snap["valid"].as_int(),
                "bits": snap["bits"].as_int(),
            }
        return responses, multi_hit, touch

    @staticmethod
    def _coerce_read_request(request: ReadRequest | Mapping[str, Any]) -> ReadRequest:
        if isinstance(request, ReadRequest):
            return request
        if isinstance(request, Mapping):
            return ReadRequest.from_mapping(request)
        raise TypeError(
            "read request must be ReadRequest or mapping, "
            f"got {type(request).__name__}"
        )

    @staticmethod
    def _coerce_write_request(write: WriteRequest | Mapping[str, Any]) -> WriteRequest:
        if isinstance(write, WriteRequest):
            return write
        if isinstance(write, Mapping):
            return WriteRequest.from_mapping(write)
        raise TypeError(
            "write request must be WriteRequest or mapping, "
            f"got {type(write).__name__}"
        )

    @staticmethod
    def _coerce_sfence_request(
        sfence: SfenceRequest | Mapping[str, Any],
    ) -> SfenceRequest:
        if isinstance(sfence, SfenceRequest):
            return sfence
        if isinstance(sfence, Mapping):
            return SfenceRequest.from_mapping(sfence)
        raise TypeError(
            "sfence request must be SfenceRequest or mapping, "
            f"got {type(sfence).__name__}"
        )

    async def _run_cycle(
        self,
        *,
        reads: Sequence[ReadRequest] = (),
        write: WriteRequest | None = None,
        sfence: SfenceRequest | None = None,
        reset: int = 0,
    ) -> CycleObservation:
        requests = [request for request in reads if request is not None]
        lanes = [request.lane for request in requests]
        if len(lanes) != len(set(lanes)):
            raise ValueError(f"duplicate read lane in one cycle: {lanes}")
        self.prepare_idle()
        self.prepare_reset(reset)
        for request in requests:
            self.prepare_read(request)
        if write is not None:
            self.prepare_write(write)
        if sfence is not None:
            self.prepare_sfence(sfence)
        await self.cycle()
        responses, multi_hit, touch = self.sample_all()
        return CycleObservation(
            cycle=self._cycle_index,
            request_lanes=tuple(sorted(lanes)),
            read_responses=responses,
            multi_hit=multi_hit,
            touch=touch,
        )

    async def step_cycle(
        self,
        *,
        reads: Sequence[ReadRequest | Mapping[str, Any]] = (),
        write: WriteRequest | Mapping[str, Any] | None = None,
        sfence: SfenceRequest | Mapping[str, Any] | None = None,
        reset: int = 0,
    ) -> CycleObservation:
        """Issue same-edge requests/write/sfence and sample the response beat."""
        typed_reads = [
            self._coerce_read_request(request)
            for request in reads
            if request is not None
        ]
        typed_write = self._coerce_write_request(write) if write is not None else None
        typed_sfence = (
            self._coerce_sfence_request(sfence) if sfence is not None else None
        )
        return await self._run_cycle(
            reads=typed_reads,
            write=typed_write,
            sfence=typed_sfence,
            reset=reset,
        )

    def _next_id(self) -> int:
        transaction_id = self._next_transaction_id
        self._next_transaction_id += 1
        return transaction_id

    def issue_read(
        self, request: ReadRequest | Mapping[str, Any]
    ) -> ReadTransaction:
        """Offer one read request without advancing time."""
        typed = self._coerce_read_request(request)
        for pending in self._pending_reads.values():
            if pending.request.lane == typed.lane:
                raise ValueError(
                    f"lane {typed.lane} already has an unaccepted read offer"
                )
        transaction = ReadTransaction(
            transaction_id=self._next_id(),
            request=typed,
            offered_cycle=self._cycle_index,
            state="offered",
        )
        self._pending_reads[transaction.transaction_id] = transaction
        return transaction

    def issue_read_many(
        self, requests: Sequence[ReadRequest | Mapping[str, Any]]
    ) -> tuple[ReadTransaction, ...]:
        issued: list[ReadTransaction] = []
        try:
            for request in requests:
                issued.append(self.issue_read(request))
        except Exception:
            for transaction in issued:
                self._pending_reads.pop(transaction.transaction_id, None)
            raise
        return tuple(issued)

    def issue_write(
        self, write: WriteRequest | Mapping[str, Any]
    ) -> WriteTransaction:
        typed = self._coerce_write_request(write)
        if self._pending_write is not None:
            raise ValueError("a write request is already offered for acceptance")
        transaction = WriteTransaction(
            transaction_id=self._next_id(),
            request=typed,
            offered_cycle=self._cycle_index,
            state="offered",
        )
        self._pending_write = transaction
        return transaction

    def issue_sfence(
        self, sfence: SfenceRequest | Mapping[str, Any]
    ) -> SfenceTransaction:
        typed = self._coerce_sfence_request(sfence)
        if self._pending_sfence is not None:
            raise ValueError("an sfence request is already offered for acceptance")
        transaction = SfenceTransaction(
            transaction_id=self._next_id(),
            request=typed,
            offered_cycle=self._cycle_index,
            state="offered",
        )
        self._pending_sfence = transaction
        return transaction

    async def accept(self) -> AcceptanceBatch:
        """Advance to the sampling edge for all currently offered requests."""
        read_transactions = list(self._pending_reads.values())
        write_transaction = self._pending_write
        sfence_transaction = self._pending_sfence
        self._pending_reads.clear()
        self._pending_write = None
        self._pending_sfence = None
        observation = await self._run_cycle(
            reads=[transaction.request for transaction in read_transactions],
            write=(
                write_transaction.request if write_transaction is not None else None
            ),
            sfence=(
                sfence_transaction.request
                if sfence_transaction is not None
                else None
            ),
        )
        for transaction in read_transactions:
            transaction.accepted_cycle = observation.cycle
            transaction.response_cycle = observation.cycle
            transaction.response = observation.response(transaction.request.lane)
            transaction.state = "accepted"
            self._awaiting_response[transaction.transaction_id] = transaction
        self._outstanding += len(read_transactions)
        if write_transaction is not None:
            write_transaction.accepted_cycle = observation.cycle
            write_transaction.state = "accepted"
        if sfence_transaction is not None:
            sfence_transaction.accepted_cycle = observation.cycle
            sfence_transaction.state = "accepted"
        return AcceptanceBatch(
            cycle=observation.cycle,
            read_lanes=tuple(
                sorted(
                    transaction.request.lane for transaction in read_transactions
                )
            ),
            write_accepted=write_transaction is not None,
            sfence_accepted=sfence_transaction is not None,
            observation=observation,
        )

    async def receive(self, transaction: ReadTransaction) -> SampledResponse:
        """Return the captured response for one accepted read transaction."""
        if not isinstance(transaction, ReadTransaction):
            raise TypeError(
                "receive expects ReadTransaction, "
                f"got {type(transaction).__name__}"
            )
        if transaction.transaction_id not in self._awaiting_response:
            if transaction.completed:
                raise RuntimeError(
                    f"response for transaction {transaction.transaction_id} "
                    "already received"
                )
            raise RuntimeError(
                f"transaction {transaction.transaction_id} has not been accepted"
            )
        self._awaiting_response.pop(transaction.transaction_id)
        if self._outstanding > 0:
            self._outstanding -= 1
        transaction.state = "completed"
        assert transaction.response is not None
        return transaction.response

    async def receive_many(
        self, transactions: Sequence[ReadTransaction]
    ) -> tuple[SampledResponse, ...]:
        return tuple([await self.receive(transaction) for transaction in transactions])

    async def reset(self, cycles: int = 2) -> None:
        """Apply active-high reset and return to an idle input state."""
        self._reset_inputs()
        self.prepare_reset(1)
        for _ in range(cycles):
            await self.cycle()
        self.prepare_idle()
        self.prepare_reset(0)
        await self.cycle()

    async def write_entry(
        self, write: WriteRequest | Mapping[str, Any]
    ) -> CycleObservation:
        self.issue_write(write)
        batch = await self.accept()
        return batch.observation

    async def read(
        self, request: ReadRequest | Mapping[str, Any]
    ) -> CycleObservation:
        transaction = self.issue_read(request)
        batch = await self.accept()
        await self.receive(transaction)
        return batch.observation

    async def read_many(
        self, requests: Sequence[ReadRequest | Mapping[str, Any]]
    ) -> CycleObservation:
        transactions = self.issue_read_many(requests)
        batch = await self.accept()
        for transaction in transactions:
            await self.receive(transaction)
        return batch.observation

    def check_response(
        self,
        matrix_id: str,
        lane: int,
        actual: Mapping[str, Any],
        expected: Mapping[str, Any],
    ) -> tuple[str, ...]:
        if self.ut_check is None:
            raise RuntimeError("env was created without a ut_check fixture")
        if isinstance(actual, SampledResponse):
            missing = sorted(name for name in expected if name not in actual)
            if missing:
                raise KeyError(
                    f"lane {lane} bound snapshot is missing expected field(s): "
                    f"{missing}"
                )
            spec_widths = self.expected_widths()[lane]
            width_mismatches = {
                name: (spec_widths[name], actual.width(name))
                for name in expected
                if name in spec_widths and actual.width(name) != spec_widths[name]
            }
            if width_mismatches:
                raise AssertionError(
                    f"lane {lane} sampled width mismatch for {matrix_id}: "
                    f"{width_mismatches}"
                )
        return compare_response(
            self.ut_check, matrix_id, expected, actual, lane=lane
        )

    def check_observation(
        self,
        matrix_id: str,
        observation: CycleObservation,
        lane: int,
        expected: Mapping[str, Any],
    ) -> tuple[str, ...]:
        return self.check_response(
            matrix_id, lane, observation.response(lane), expected
        )

    def expected_for(
        self, entries, request: ReadRequest | Mapping[str, Any]
    ) -> dict[str, Any]:
        typed = self._coerce_read_request(request)
        return expected_read_fields(entries, typed, self._csr_state)

    def bound_response_widths(self) -> dict[int, dict[str, int]]:
        result: dict[int, dict[str, int]] = {}
        for lane in range(LANE_COUNT):
            widths = self.sample_lane_with_widths(lane)
            result[lane] = {name: width for name, (_, width) in widths.items()}
        return result

    def expected_widths(self) -> dict[int, dict[str, int]]:
        return {
            lane: expected_response_widths(
                lane, stage2_present=self.ports.read_resp_stage2[lane]
            )
            for lane in range(LANE_COUNT)
        }

    def uncompared_fields(
        self, expected: Mapping[str, Any], actual: Mapping[str, Any]
    ) -> tuple[str, ...]:
        return uncompared_response_fields(expected, actual)

    async def finish(self, timeout_cycles: int = 0, observe_cycles: int = 0) -> None:
        """Check transaction conservation without fabricating responses."""
        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("timeout_cycles and observe_cycles must be non-negative")
        if self._pending_reads:
            raise AssertionError(
                f"{len(self._pending_reads)} unaccepted read offer(s) outstanding"
            )
        if self._pending_write is not None or self._pending_sfence is not None:
            raise AssertionError("unaccepted control request outstanding")
        if self._outstanding:
            raise AssertionError(
                f"{self._outstanding} read response obligation(s) outstanding"
            )
        if self._awaiting_response:
            raise AssertionError(
                f"{len(self._awaiting_response)} read response(s) not received"
            )
        for _ in range(observe_cycles):
            observation = await self._run_cycle()
            if observation.request_lanes:
                raise AssertionError("idle observation cycle issued a request")
